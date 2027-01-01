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


_REAL_HTTPX_CLIENT = httpx.Client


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
    return _REAL_HTTPX_CLIENT(transport=httpx.MockTransport(handler), headers={"User-Agent": "OpenCurator/1.0 (https://opencurator.net; contact@opencurator.net)"})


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


def test_verify_entity_selecciona_por_matching_bidireccional(tmp_path, monkeypatch):
    """AC13: --entity 'Murray Rothbard' selecciona murray-n-rothbard.md."""
    monkeypatch.chdir(tmp_path)
    (tmp_path / "00_inbox").mkdir(); (tmp_path / "10_docs").mkdir()
    p = (tmp_path / "_meta/queue_drafts/murray-n-rothbard.md")
    p.parent.mkdir(parents=True, exist_ok=True)
    draft = PerfilDraft.model_validate({
        "entidad": "Murray N. Rothbard",
        "tipo": "autor",
        "estado": "pendiente_revision",
        "generado": datetime(2026, 6, 1, tzinfo=timezone.utc),
        "origen": "queue",
    })
    p.write_text(draft.to_markdown("## Resumen\n\nTexto.\n\n## Referencias\n\n- ref\n"), encoding="utf-8")

    import core.verification as ver_mod
    real = ver_mod.ClienteWiki
    def fake_client(*a, **k):
        k["client"] = _mock_client()
        return real(*a, **k)
    monkeypatch.setattr(ver_mod, "ClienteWiki", fake_client)

    res = runner.invoke(app, ["verify", "--apply", "--entity", "Murray Rothbard"])
    assert res.exit_code == 0, res.output
    texto = p.read_text(encoding="utf-8")
    fm = yaml.safe_load(texto.split("---")[1])
    assert fm["verificacion"]["wikidata_qid"] == "Q297079"


def test_verify_entity_huerta_slug_subsecuencia(tmp_path, monkeypatch):
    """AC13: --entity 'Jesús Huerta de Soto' selecciona huerta-de-soto.md."""
    monkeypatch.chdir(tmp_path)
    (tmp_path / "00_inbox").mkdir(); (tmp_path / "10_docs").mkdir()
    p = (tmp_path / "_meta/queue_drafts/huerta-de-soto.md")
    p.parent.mkdir(parents=True, exist_ok=True)
    draft = PerfilDraft.model_validate({
        "entidad": "Huerta de Soto",
        "tipo": "autor",
        "estado": "pendiente_revision",
        "generado": datetime(2026, 6, 1, tzinfo=timezone.utc),
        "origen": "queue",
    })
    p.write_text(draft.to_markdown("## Resumen\n\nTexto.\n\n## Referencias\n\n- ref\n"), encoding="utf-8")

    def handler(request: httpx.Request):
        url = str(request.url)
        if "wbsearchentities" in url:
            return httpx.Response(200, json={"search": [{"id": "Q717658", "label": "Jesús Huerta de Soto"}]})
        if "/entities/items/Q717658" in url and "statements" not in url:
            return httpx.Response(200, json={"id": "Q717658", "labels": {"es": "Jesús Huerta de Soto"}, "statements": {}})
        return httpx.Response(200, json={"query": {"pages": {"1": {"missing": ""}}}})

    import core.verification as ver_mod
    real = ver_mod.ClienteWiki
    def fake_client(*a, **k):
        k["client"] = httpx.Client(transport=httpx.MockTransport(handler), headers={"User-Agent": "OpenCurator/1.0 (https://opencurator.net; contact@opencurator.net)"})
        return real(*a, **k)
    monkeypatch.setattr(ver_mod, "ClienteWiki", fake_client)

    res = runner.invoke(app, ["verify", "--apply", "--entity", "Jesús Huerta de Soto"])
    assert res.exit_code == 0, res.output
    fm = yaml.safe_load(p.read_text(encoding="utf-8").split("---")[1])
    assert fm["verificacion"]["wikidata_qid"] == "Q717658"


def test_verify_entity_n_multiples_avisa_dry_run_y_apply(tmp_path, monkeypatch):
    """AC14: N>1 => procesa todos + aviso amarillo en dry-run y en --apply."""
    monkeypatch.chdir(tmp_path)
    (tmp_path / "00_inbox").mkdir(); (tmp_path / "10_docs").mkdir()
    for name, entidad in [("huerta-de-soto.md", "Huerta de Soto"), ("jesus-huerta-de-soto.md", "Jesus Huerta de Soto")]:
        p = tmp_path / "_meta/queue_drafts" / name
        draft = PerfilDraft.model_validate({
            "entidad": entidad, "tipo": "autor", "estado": "pendiente_revision",
            "generado": datetime(2026, 6, 1, tzinfo=timezone.utc), "origen": "queue",
        })
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(draft.to_markdown("## Resumen\n\nTexto.\n\n## Referencias\n\n- ref\n"), encoding="utf-8")

    def handler(request: httpx.Request):
        url = str(request.url)
        if "wbsearchentities" in url:
            label = "Jesús Huerta de Soto" if "Jesus" in url or "Huerta" in url else "X"
            return httpx.Response(200, json={"search": [{"id": "Q717658", "label": label}]})
        if "/entities/items/Q717658" in url and "statements" not in url:
            return httpx.Response(200, json={"id": "Q717658", "labels": {"es": "Jesús Huerta de Soto"}, "statements": {}})
        return httpx.Response(200, json={"query": {"pages": {"1": {"missing": ""}}}})

    import core.verification as ver_mod
    real = ver_mod.ClienteWiki
    def fake_client(*a, **k):
        k["client"] = httpx.Client(transport=httpx.MockTransport(handler), headers={"User-Agent": "OpenCurator/1.0 (https://opencurator.net; contact@opencurator.net)"})
        return real(*a, **k)
    monkeypatch.setattr(ver_mod, "ClienteWiki", fake_client)

    # dry-run
    res = runner.invoke(app, ["verify", "--entity", "Huerta de Soto"])
    assert res.exit_code == 0, res.output
    assert "matchea 2 archivos" in res.output
    assert "Dry-run" in res.output

    # apply: también avisa y escribe ambos
    res2 = runner.invoke(app, ["verify", "--apply", "--entity", "Huerta de Soto"])
    assert res2.exit_code == 0, res2.output
    assert "matchea 2 archivos" in res2.output
    for name in ["huerta-de-soto.md", "jesus-huerta-de-soto.md"]:
        fm = yaml.safe_load((tmp_path / "_meta/queue_drafts" / name).read_text(encoding="utf-8").split("---")[1])
        assert fm["verificacion"]["wikidata_qid"] == "Q717658"


def test_verify_posicional_alias_entity(tmp_path, monkeypatch):
    """AC14: posicional + flags externos actúa como --entity con mismo matching."""
    monkeypatch.chdir(tmp_path)
    (tmp_path / "00_inbox").mkdir(); (tmp_path / "10_docs").mkdir()
    p = (tmp_path / "_meta/queue_drafts/murray-n-rothbard.md")
    p.parent.mkdir(parents=True, exist_ok=True)
    draft = PerfilDraft.model_validate({
        "entidad": "Murray N. Rothbard", "tipo": "autor", "estado": "pendiente_revision",
        "generado": datetime(2026, 6, 1, tzinfo=timezone.utc), "origen": "queue",
    })
    p.write_text(draft.to_markdown("## Resumen\n\nTexto.\n\n## Referencias\n\n- ref\n"), encoding="utf-8")

    import core.verification as ver_mod
    real = ver_mod.ClienteWiki
    def fake_client(*a, **k):
        k["client"] = _mock_client()
        return real(*a, **k)
    monkeypatch.setattr(ver_mod, "ClienteWiki", fake_client)

    # posicional tratado como --entity porque se pasa junto a --apply
    res = runner.invoke(app, ["verify", "--apply", "murray-n-rothbard"])
    assert res.exit_code == 0, res.output
    fm = yaml.safe_load(p.read_text(encoding="utf-8").split("---")[1])
    assert fm["verificacion"]["wikidata_qid"] == "Q297079"


def test_verify_entity_cero_matches_amarillo(tmp_path, monkeypatch):
    """AC14: 0 matches => amarillo, exit 0."""
    monkeypatch.chdir(tmp_path)
    (tmp_path / "00_inbox").mkdir(); (tmp_path / "10_docs").mkdir()
    _draft(tmp_path)

    import core.verification as ver_mod
    real = ver_mod.ClienteWiki
    def fake_client(*a, **k):
        k["client"] = _mock_client()
        return real(*a, **k)
    monkeypatch.setattr(ver_mod, "ClienteWiki", fake_client)

    res = runner.invoke(app, ["verify", "--apply", "--entity", "Nadie Existe"])
    assert res.exit_code == 0, res.output
    assert "No se" in res.output


# --- progress + --quiet (add-verify-progress) ---


def _mock_client_dos():
    def handler(request: httpx.Request):
        url = str(request.url)
        if "wbsearchentities" in url:
            q = request.url.params.get("search", "")
            qid = "Q1" if "Alpha" in q else "Q2"
            return httpx.Response(200, json={"search": [{"id": qid, "label": q}]})
        if "/entities/items/" in url and "statements" not in url:
            qid = url.split("/items/")[-1].split(".")[0]
            return httpx.Response(200, json={"id": qid, "labels": {"es": qid}, "statements": {}})
        if "wikipedia.org" in url:
            return httpx.Response(200, json={"query": {"pages": {"1": {"title": "T", "extract": "E.", "fullurl": "https://es.wikipedia.org/wiki/T", "revisions": [{"timestamp": "2024-01-01T00:00:00Z"}]}}}})
        if "wikiquote.org" in url:
            return httpx.Response(200, json={"query": {"pages": {"1": {"missing": ""}}}})
        return httpx.Response(404, json={})
    return _REAL_HTTPX_CLIENT(transport=httpx.MockTransport(handler), headers={"User-Agent": "OpenCurator/1.0 (https://opencurator.net; contact@opencurator.net)"})


def _dos_drafts(base: Path) -> None:
    _draft(base)
    now = datetime(2026, 6, 1, tzinfo=timezone.utc)
    otro = PerfilDraft.model_validate({
        "entidad": "Alpha Beta",
        "tipo": "concepto",
        "estado": "pendiente_revision",
        "generado": now,
        "origen": "queue",
    })
    p = base / "_meta" / "queue_drafts" / "alpha-beta.md"
    p.write_text(otro.to_markdown("## Resumen\n\nTexto.\n\n## Referencias\n\n- ref\n"), encoding="utf-8")


def test_verify_progress_single_file_p13(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "00_inbox").mkdir(); (tmp_path / "10_docs").mkdir()
    _draft(tmp_path)
    monkeypatch.setattr("core.verification.httpx.Client", lambda *a, **k: _mock_client())
    res = runner.invoke(app, ["verify"])
    assert res.exit_code == 0, res.output
    assert "Resolviendo 1/1: Murray Rothbard..." in res.output
    assert "Aplicando 1/1: Murray Rothbard..." in res.output
    # tabla presente después
    assert "Murray Rothbard" in res.output


def test_verify_progress_multi_file_p14(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "00_inbox").mkdir(); (tmp_path / "10_docs").mkdir()
    _dos_drafts(tmp_path)
    monkeypatch.setattr("core.verification.httpx.Client", lambda *a, **k: _mock_client_dos())
    res = runner.invoke(app, ["verify"])
    assert res.exit_code == 0, res.output
    assert "Resolviendo 1/2:" in res.output
    assert "Resolviendo 2/2:" in res.output
    assert "Aplicando 1/2:" in res.output
    assert "Aplicando 2/2:" in res.output


def test_verify_progress_no_targets_p15(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "00_inbox").mkdir(); (tmp_path / "10_docs").mkdir()
    res = runner.invoke(app, ["verify"])
    assert res.exit_code == 0
    assert "Resolviendo" not in res.output
    assert "Aplicando" not in res.output


def test_verify_progress_apply_same_as_dry_run_p16(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "00_inbox").mkdir(); (tmp_path / "10_docs").mkdir()
    _draft(tmp_path)

    def run(args):
        monkeypatch.setattr("core.verification.httpx.Client", lambda *a, **k: _mock_client())
        return runner.invoke(app, args)

    dry = run(["verify"])
    # reset draft
    _draft(tmp_path)
    ap = run(["verify", "--apply"])
    import re as _re
    def lines(s):
        return _re.findall(r"(Resolviendo \d+/\d+: .*?\.\.\.|Aplicando \d+/\d+: .*?\.\.\.)", s)
    assert lines(dry.output) == lines(ap.output)


def test_verify_progress_stream_split_p17(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "00_inbox").mkdir(); (tmp_path / "10_docs").mkdir()
    _draft(tmp_path)
    monkeypatch.setattr("core.verification.httpx.Client", lambda *a, **k: _mock_client())
    res = runner.invoke(app, ["verify"])
    assert res.exit_code == 0
    # stderr tiene progreso
    assert "Resolviendo 1/1:" in (res.stderr or "")
    assert "Aplicando 1/1:" in (res.stderr or "")
    # stdout no tiene progreso
    assert "Resolviendo" not in (res.stdout or "")
    assert "Aplicando" not in (res.stdout or "")
    # stdout sí tiene tabla/resumen
    assert "Murray Rothbard" in (res.stdout or "")
    assert "Dry-run" in (res.stdout or "")


def test_verify_progress_non_tty_no_ansi_p18(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "00_inbox").mkdir(); (tmp_path / "10_docs").mkdir()
    _draft(tmp_path)
    monkeypatch.setattr("core.verification.httpx.Client", lambda *a, **k: _mock_client())
    res = runner.invoke(app, ["verify"])
    err = res.stderr or ""
    assert "\r" not in err
    assert "\x1b[" not in err
    # líneas completas
    assert "Resolviendo 1/1: Murray Rothbard...\n" in err


def test_verify_progress_truncation_p19(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("COLUMNS", "50")
    (tmp_path / "00_inbox").mkdir(); (tmp_path / "10_docs").mkdir()
    now = datetime(2026, 6, 1, tzinfo=timezone.utc)
    draft = PerfilDraft.model_validate({
        "entidad": "Nombre Extremadamente Largo Para Forzar Truncamiento En Consola",
        "tipo": "concepto",
        "estado": "pendiente_revision",
        "generado": now,
        "origen": "queue",
    })
    p = tmp_path / "_meta" / "queue_drafts" / "largo.md"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(draft.to_markdown("## Resumen\n\nTexto.\n\n## Referencias\n\n- ref\n"), encoding="utf-8")

    def handler(request: httpx.Request):
        url = str(request.url)
        if "wbsearchentities" in url:
            return httpx.Response(200, json={"search": [{"id": "Q1", "label": "x"}]})
        if "/entities/items/" in url and "statements" not in url:
            return httpx.Response(200, json={"id": "Q1", "labels": {"es": "x"}, "statements": {}})
        if "wikipedia.org" in url:
            return httpx.Response(200, json={"query": {"pages": {"1": {"missing": ""}}}})
        if "wikiquote.org" in url:
            return httpx.Response(200, json={"query": {"pages": {"1": {"missing": ""}}}})
        return httpx.Response(404, json={})
    client = _REAL_HTTPX_CLIENT(transport=httpx.MockTransport(handler), headers={"User-Agent": "OpenCurator/1.0 (https://opencurator.net; contact@opencurator.net)"})
    monkeypatch.setattr("core.verification.httpx.Client", lambda *a, **k: client)
    res = runner.invoke(app, ["verify"])
    assert res.exit_code == 0, res.output
    err = res.stderr or ""
    # la línea contiene el prefijo y contador intactos y un truncamiento
    assert "Aplicando 1/1:" in err
    assert "…" in err
    # no debe contener el nombre completo
    assert "Nombre Extremadamente Largo Para Forzar Truncamiento En Consola..." not in err


def test_verify_progress_subcontador_obras_p20(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "00_inbox").mkdir(); (tmp_path / "10_docs").mkdir()
    now = datetime(2026, 6, 1, tzinfo=timezone.utc)
    draft = PerfilDraft.model_validate({
        "entidad": "Murray Rothbard",
        "tipo": "autor",
        "estado": "pendiente_revision",
        "generado": now,
        "origen": "queue",
        "obras": [{"titulo": "A"}, {"titulo": "B"}],
    })
    p = tmp_path / "_meta" / "queue_drafts" / "m.md"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(draft.to_markdown("## Resumen\n\nT.\n\n## Referencias\n\n- r\n"), encoding="utf-8")

    def handler(request: httpx.Request):
        url = str(request.url)
        if "wbsearchentities" in url:
            q = request.url.params.get("search", "")
            return httpx.Response(200, json={"search": [{"id": "Q1", "label": q}]})
        if "/entities/items/" in url and "statements" not in url:
            qid = url.split("/items/")[-1].split(".")[0]
            return httpx.Response(200, json={"id": qid, "labels": {"es": qid}, "statements": {}})
        if "wikipedia.org" in url:
            return httpx.Response(200, json={"query": {"pages": {"1": {"title": "T", "extract": "E.", "fullurl": "https://es.wikipedia.org/wiki/T", "revisions": [{"timestamp": "2024-01-01T00:00:00Z"}]}}}})
        if "wikiquote.org" in url:
            return httpx.Response(200, json={"query": {"pages": {"1": {"missing": ""}}}})
        return httpx.Response(404, json={})
    client = _REAL_HTTPX_CLIENT(transport=httpx.MockTransport(handler), headers={"User-Agent": "OpenCurator/1.0 (https://opencurator.net; contact@opencurator.net)"})
    monkeypatch.setattr("core.verification.httpx.Client", lambda *a, **k: client)
    res = runner.invoke(app, ["verify"])
    assert res.exit_code == 0, res.output
    err = res.stderr or ""
    assert "(obras 0/2)" in err
    assert "(obras 2/2)" in err
    # resolución no lleva sub-contador
    res_lines = [l for l in err.splitlines() if l.startswith("Resolviendo")]
    assert all("(obras" not in l for l in res_lines)


def test_verify_vigencia_sin_progreso_p21(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "00_inbox").mkdir(); (tmp_path / "10_docs").mkdir()
    _escribir_doc(tmp_path / "10_docs", "Título", "doc-a")
    res = runner.invoke(app, ["verify", "doc-a"])
    assert res.exit_code == 0
    assert "Resolviendo" not in res.output
    assert "Aplicando" not in res.output


def test_verify_progress_entity_n_p22(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "00_inbox").mkdir(); (tmp_path / "10_docs").mkdir()
    now = datetime(2026, 6, 1, tzinfo=timezone.utc)
    for slug, nombre in [("huerta-de-soto.md", "Huerta de Soto"), ("jesus-huerta-de-soto.md", "Jesus Huerta de Soto")]:
        draft = PerfilDraft.model_validate({"entidad": nombre, "tipo": "autor", "estado": "pendiente_revision", "generado": now, "origen": "queue"})
        p = tmp_path / "_meta/queue_drafts" / slug
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(draft.to_markdown("## Resumen\n\nx\n"), encoding="utf-8")
    monkeypatch.setattr("core.verification.httpx.Client", lambda *a, **k: _mock_client_dos())
    res = runner.invoke(app, ["verify", "--entity", "Huerta de Soto"])
    assert res.exit_code == 0, res.output
    # Y=2
    assert "Resolviendo 2/2:" in res.output
    assert "Aplicando 2/2:" in res.output


def test_verify_quiet_suprime_progreso_y_avisos_p23(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "00_inbox").mkdir(); (tmp_path / "10_docs").mkdir()
    _draft(tmp_path)
    monkeypatch.setattr("core.verification.httpx.Client", lambda *a, **k: _mock_client())
    res = runner.invoke(app, ["verify", "--quiet"])
    assert res.exit_code == 0, res.output
    assert "Resolviendo" not in res.output
    assert "Aplicando" not in res.output
    assert "Aviso:" not in res.output
    # contrato conservado
    assert "Murray Rothbard" in res.output
    assert "Dry-run" in res.output


def test_verify_quiet_con_error_p24(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    # no inicializado -> error
    res = runner.invoke(app, ["verify", "--apply", "--quiet"])
    assert res.exit_code == 2
    assert "Error" in res.output


def test_verify_quiet_no_results_p25(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "00_inbox").mkdir(); (tmp_path / "10_docs").mkdir()
    res = runner.invoke(app, ["verify", "--quiet"])
    assert res.exit_code == 0
    assert "No se encontraron borradores ni perfiles para verificar." in res.output


def test_verify_quiet_vigencia_sin_efecto_p26(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "00_inbox").mkdir(); (tmp_path / "10_docs").mkdir()
    _escribir_doc(tmp_path / "10_docs", "Título", "doc-a")
    # --quiet no rompe modo vigencia
    res = runner.invoke(app, ["verify", "doc-a", "--quiet"])
    # vigencia no acepta --quiet como flag propia (se interpreta como externo?),
    # pero lo importante es que no rompe y no muestra progreso.
    assert "Resolviendo" not in res.output
    assert "Aplicando" not in res.output


def test_verify_p27_contrato_legacy_sin_modificar(tmp_path, monkeypatch):
    """P27: contrato legacy visible (avisos/tabla/final/exit codes) sin --quiet."""
    monkeypatch.chdir(tmp_path)
    (tmp_path / "00_inbox").mkdir(); (tmp_path / "10_docs").mkdir()

    # sin resultados: exit 0 + mensaje amarillo
    res = runner.invoke(app, ["verify"])
    assert res.exit_code == 0
    assert "No se encontraron borradores ni perfiles para verificar." in res.output

    # error: exit 2 + Error rojo visible
    res_err = runner.invoke(app, ["verify", "--lang", "en"])
    assert res_err.exit_code == 2
    assert "Error" in res_err.output

    # con resultado + aviso legacy (archivo sin frontmatter excluido): aviso visible sin --quiet
    _draft(tmp_path)
    malo = tmp_path / "_meta" / "queue_drafts" / "malo.md"
    malo.write_text("sin frontmatter\n", encoding="utf-8")
    monkeypatch.setattr("core.verification.httpx.Client", lambda *a, **k: _mock_client())
    res2 = runner.invoke(app, ["verify"])
    assert res2.exit_code == 0, res2.output
    # avisos visibles sin --quiet (contrato legacy)
    assert "Aviso:" in res2.output
    assert "sin frontmatter" in res2.output
    # tabla columnas
    for col in ["Entidad", "Tipo", "Estado", "Q-id", "Confianza"]:
        assert col in res2.output
    # línea final
    assert "Dry-run: no se escribió ningún archivo. Usa --apply para persistir." in res2.output


def test_verify_p28_tty_renderiza_cr_y_finaliza_newline():
    """P28: TTY reemplaza en línea con \r y finaliza con newline única."""
    from cli.main import _crear_hook_progreso
    from core.verification import EventoProgresoVerificacion

    class FakeTTY:
        def __init__(self):
            self.buf = ""

        def write(self, s):
            self.buf += s
            return len(s)

        def flush(self):
            pass

        def isatty(self):
            return True

    stream = FakeTTY()
    hook, finalizar = _crear_hook_progreso(stream, is_tty=True, width=80)

    hook(EventoProgresoVerificacion(etapa="resolviendo", x=1, y=2, entidad="Murray Rothbard"))
    hook(EventoProgresoVerificacion(etapa="aplicando", x=1, y=2, entidad="Murray Rothbard", obras_k=0, obras_n=2))
    hook(EventoProgresoVerificacion(etapa="aplicando", x=1, y=2, entidad="Murray Rothbard", obras_k=1, obras_n=2))

    # updates en TTY: \r y sin newline por evento
    assert "\r" in stream.buf
    assert "\n" not in stream.buf
    assert stream.buf.count("\r") == 3
    assert "Resolviendo 1/2: Murray Rothbard..." in stream.buf
    assert "Aplicando 1/2: Murray Rothbard (obras 0/2)..." in stream.buf
    assert "Aplicando 1/2: Murray Rothbard (obras 1/2)..." in stream.buf

    finalizar()
    assert stream.buf.endswith("\n")
    assert stream.buf.count("\n") == 1
    # segunda finalización no repite newline
    finalizar()
    assert stream.buf.count("\n") == 1


def test_verify_p28_tty_truncamiento_conserva_prefijo_y_sufijo():
    """P28 (truncamiento en TTY): entidad se acorta, prefijo/sufijo intactos."""
    from cli.main import _crear_hook_progreso
    from core.verification import EventoProgresoVerificacion

    class FakeTTY:
        def __init__(self):
            self.buf = ""

        def write(self, s):
            self.buf += s
            return len(s)

        def flush(self):
            pass

        def isatty(self):
            return True

    stream = FakeTTY()
    hook, _ = _crear_hook_progreso(stream, is_tty=True, width=50)
    hook(EventoProgresoVerificacion(
        etapa="aplicando", x=1, y=1,
        entidad="Nombre Extremadamente Largo Para Forzar Truncamiento En Consola",
        obras_k=0, obras_n=2,
    ))
    # solo hay una línea (sin newline aún)
    linea = stream.buf.replace("\r", "").replace("\x1b[K", "")
    assert linea.startswith("Aplicando 1/1: ")
    assert linea.endswith("(obras 0/2)...")
    assert "…" in linea
    assert "Nombre Extremadamente Largo Para Forzar Truncamiento En Consola" not in linea
    assert len(linea) <= 50
