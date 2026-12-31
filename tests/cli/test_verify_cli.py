from __future__ import annotations

from pathlib import Path

import httpx
import yaml
from typer.testing import CliRunner

from cli.main import app
from core.ingestion.assembler import ensamblar_documento
from schemas.perfil import PerfilDraft
from datetime import datetime, timezone

runner = CliRunner()


def _escribir_doc(directorio: Path, titulo: str, doc_id: str) -> Path:
    doc = ensamblar_documento(
        "Cuerpo.",
        {"titulo": titulo, "tags": [], "conceptos": [], "resumen": "r"},
        {"id": "s", "tipo": "pdf", "archivo_original": "o.pdf"},
    )
    doc.id = doc_id
    directorio.mkdir(parents=True, exist_ok=True)
    destino = directorio / f"{doc_id}.md"
    destino.write_text(doc.to_markdown("Cuerpo."), encoding="utf-8")
    return destino


def _draft(base: Path) -> Path:
    now = datetime(2026, 6, 1, tzinfo=timezone.utc)
    draft = PerfilDraft.model_validate({
        "entidad": "Murray Rothbard",
        "tipo": "autor",
        "estado": "pendiente_revision",
        "generado": now,
        "origen": "queue",
    })
    p = base / "_meta" / "queue_drafts" / "murray-rothbard.md"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(draft.to_markdown("## Resumen\n\nTexto.\n\n## Referencias\n\n- ref\n"), encoding="utf-8")
    return p


def _mock_client():
    def handler(request: httpx.Request):
        url = str(request.url)
        if "wbsearchentities" in url:
            return httpx.Response(200, json={"search": [{"id": "Q297079", "label": "Murray Rothbard"}]})
        if "/entities/items/Q297079" in url and "statements" not in url:
            return httpx.Response(200, json={"id": "Q297079", "labels": {"es": "Murray Rothbard"}, "statements": {}})
        if "wikipedia.org" in url:
            return httpx.Response(200, json={"query": {"pages": {"1": {"title": "Murray Rothbard", "extract": "Eco.", "fullurl": "https://es.wikipedia.org/wiki/Murray_Rothbard", "revisions": [{"timestamp": "2024-01-01T00:00:00Z"}]}}}})
        if "wikiquote.org" in url:
            return httpx.Response(200, json={"query": {"pages": {"1": {"missing": ""}}}})
        return httpx.Response(404, json={})
    return httpx.Client(transport=httpx.MockTransport(handler), headers={"User-Agent": "OpenCurator/1.0 (https://opencurator.net; contact@opencurator.net)"})


def test_verify_externo_proyecto_no_inicializado(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    res = runner.invoke(app, ["verify", "--apply"])
    assert res.exit_code == 2
    assert "oc init" in res.output


def test_verify_externo_sin_targets(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "00_inbox").mkdir(); (tmp_path / "10_docs").mkdir()
    res = runner.invoke(app, ["verify", "--apply"])
    assert res.exit_code == 0
    assert "No se" in res.output


def test_verify_externo_lang_invalido(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "00_inbox").mkdir(); (tmp_path / "10_docs").mkdir()
    res = runner.invoke(app, ["verify", "--lang", "en"])
    assert res.exit_code == 2
    assert "solo" in res.output.lower() or "es" in res.output.lower()


def test_verify_dry_run_no_escribe(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "00_inbox").mkdir(); (tmp_path / "10_docs").mkdir()
    p = _draft(tmp_path)
    antes = p.read_text(encoding="utf-8")

    import core.verification as ver_mod

    real = ver_mod.ClienteWiki
    def fake_client(*a, **k):
        k["client"] = _mock_client()
        return real(*a, **k)
    monkeypatch.setattr(ver_mod, "ClienteWiki", fake_client)

    res = runner.invoke(app, ["verify"])
    assert res.exit_code == 0, res.output
    assert "Dry-run" in res.output
    assert p.read_text(encoding="utf-8") == antes


def test_verify_apply_escribe(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "00_inbox").mkdir(); (tmp_path / "10_docs").mkdir()
    p = _draft(tmp_path)

    import core.verification as ver_mod
    real = ver_mod.ClienteWiki
    def fake_client(*a, **k):
        k["client"] = _mock_client()
        return real(*a, **k)
    monkeypatch.setattr(ver_mod, "ClienteWiki", fake_client)

    res = runner.invoke(app, ["verify", "--apply"])
    assert res.exit_code == 0, res.output
    texto = p.read_text(encoding="utf-8")
    fm = yaml.safe_load(texto.split("---")[1])
    assert fm["verificacion"]["wikidata_qid"] == "Q297079"
    assert "## Fuentes externas" in texto


def test_verify_fallo_red_no_aborta(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "00_inbox").mkdir(); (tmp_path / "10_docs").mkdir()
    p = _draft(tmp_path)

    def handler(request: httpx.Request):
        if "wbsearchentities" in str(request.url):
            raise httpx.ConnectError("boom", request=request)
        return httpx.Response(404, json={})
    import core.verification as ver_mod
    real = ver_mod.ClienteWiki
    def fake_client(*a, **k):
        k["client"] = httpx.Client(transport=httpx.MockTransport(handler))
        return real(*a, **k)
    monkeypatch.setattr(ver_mod, "ClienteWiki", fake_client)

    res = runner.invoke(app, ["verify", "--apply"])
    # spec: per-entity network degradation => yellow warning, exit 0
    assert res.exit_code == 0, res.output
    texto = p.read_text(encoding="utf-8")
    fm = yaml.safe_load(texto.split("---")[1])
    assert fm["verificacion"]["verificado"] is False
    assert fm["verificacion"]["razon"] in {"sin_conexion", "verificacion_pendiente", "error_api"}
