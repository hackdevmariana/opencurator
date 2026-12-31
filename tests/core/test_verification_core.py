from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import httpx
import yaml

from core.verification import (
    USER_AGENT,
    ClienteWiki,
    aplicar_enriquecimiento_cuerpo,
    verificar_terceros,
)
from schemas.perfil import PerfilDraft


NOW = datetime(2026, 6, 1, 12, 0, 0, tzinfo=timezone.utc)


def _draft(path: Path, **fm) -> Path:
    base = {
        "entidad": "Murray Rothbard",
        "tipo": "autor",
        "estado": "pendiente_revision",
        "generado": NOW,
        "origen": "queue",
    }
    base.update(fm)
    draft = PerfilDraft.model_validate(base)
    cuerpo = "## Resumen\n\nTexto.\n\n## Obras mencionadas\n\n- **Man, Economy, and State** — 1962\n\n## Referencias\n\n- ref interna\n"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(draft.to_markdown(cuerpo), encoding="utf-8")
    return path


def _mock_transport(handler):
    return httpx.MockTransport(handler)


def test_matching_alta_autor_y_fuentes(tmp_path: Path):
    calls = []

    def handler(request: httpx.Request):
        calls.append((str(request.url), request.headers.get("User-Agent")))
        url = str(request.url)
        if "wbsearchentities" in url:
            return httpx.Response(200, json={"search": [{"id": "Q297079", "label": "Murray Rothbard"}]})
        if "/entities/items/Q297079" in url and "statements" not in url:
            return httpx.Response(200, json={"id": "Q297079", "labels": {"es": "Murray Rothbard"}, "aliases": {"es": []}, "statements": {}})
        if "es.wikipedia.org" in url:
            return httpx.Response(200, json={"query": {"pages": {"1": {"title": "Murray Rothbard", "extract": "Economista.", "fullurl": "https://es.wikipedia.org/wiki/Murray_Rothbard", "revisions": [{"timestamp": "2024-01-01T00:00:00Z"}]}}}})
        if "es.wikiquote.org" in url:
            return httpx.Response(200, json={"query": {"pages": {"2": {"title": "Murray Rothbard", "extract": "La libertad es importante para todos los seres humanos.", "fullurl": "https://es.wikiquote.org/wiki/Murray_Rothbard"}}}})
        return httpx.Response(404, json={})

    base = tmp_path
    (base / "00_inbox").mkdir()
    (base / "10_docs").mkdir()
    _draft(base / "_meta/queue_drafts/murray-rothbard.md", entidad="Murray Rothbard", tipo="autor")

    client = httpx.Client(transport=_mock_transport(handler), headers={"User-Agent": USER_AGENT})
    informe = verificar_terceros(base, aplicar=True, now=NOW, client=client, min_interval_s=0)
    assert len(informe.resultados) == 1
    r = informe.resultados[0]
    assert r.verificacion is not None
    assert r.verificacion.verificado is True
    assert r.verificacion.confianza == "alta"
    assert r.verificacion.wikidata_qid == "Q297079"

    # UA en todas las requests
    assert all(ua == USER_AGENT for _, ua in calls)

    texto = (base / "_meta/queue_drafts/murray-rothbard.md").read_text(encoding="utf-8")
    fm = yaml.safe_load(texto.split("---")[1])
    assert fm["verificacion"]["wikidata_qid"] == "Q297079"
    assert "## Frases destacadas" in texto
    assert "## Fuentes externas" in texto
    assert "## Referencias" in texto
    # Referencias preservada
    assert "- ref interna" in texto


def test_baja_ambiguedad_no_qid_unico(tmp_path: Path):
    def handler(request: httpx.Request):
        url = str(request.url)
        if "wbsearchentities" in url:
            return httpx.Response(200, json={"search": [
                {"id": "Q1", "label": "John Smith"},
                {"id": "Q2", "label": "John Smith"},
            ]})
        if "/entities/items/Q1" in url and "statements" not in url:
            return httpx.Response(200, json={"id": "Q1", "labels": {"es": "John Smith"}, "statements": {}})
        return httpx.Response(404, json={})

    base = tmp_path
    (base / "00_inbox").mkdir(); (base / "10_docs").mkdir()
    _draft(base / "_meta/queue_drafts/john-smith.md", entidad="John Smith", tipo="autor")
    client = httpx.Client(transport=_mock_transport(handler), headers={"User-Agent": USER_AGENT})
    informe = verificar_terceros(base, aplicar=True, now=NOW, client=client, min_interval_s=0)
    v = informe.resultados[0].verificacion
    assert v.verificado is False
    assert v.razon == "candidatos_ambiguos"
    assert v.wikidata_qid is None
    assert v.candidatos_wikidata == ["Q1", "Q2"]


def test_no_encontrado(tmp_path: Path):
    def handler(request: httpx.Request):
        if "wbsearchentities" in str(request.url):
            return httpx.Response(200, json={"search": []})
        return httpx.Response(404, json={})
    base = tmp_path; (base/"00_inbox").mkdir(); (base/"10_docs").mkdir()
    _draft(base / "_meta/queue_drafts/nadie.md", entidad="Nadie Raro", tipo="concepto")
    client = httpx.Client(transport=_mock_transport(handler), headers={"User-Agent": USER_AGENT})
    informe = verificar_terceros(base, aplicar=True, now=NOW, client=client, min_interval_s=0)
    v = informe.resultados[0].verificacion
    assert v.verificado is False
    assert v.razon == "entidad_no_encontrada_en_wikidata"


def test_fallback_429_backoff_y_pendiente(tmp_path: Path):
    sleeps = []
    calls = {"n": 0}

    def handler(request: httpx.Request):
        if "wbsearchentities" in str(request.url):
            calls["n"] += 1
            return httpx.Response(429, json={"error": "rate"})
        return httpx.Response(404, json={})

    base = tmp_path; (base/"00_inbox").mkdir(); (base/"10_docs").mkdir()
    _draft(base / "_meta/queue_drafts/x.md", entidad="X", tipo="autor")
    transport = _mock_transport(handler)
    client = httpx.Client(transport=transport, headers={"User-Agent": USER_AGENT})
    # monkeypatch sleep via custom client wrapper by using verificar_terceros? easier: use ClienteWiki directly
    from core.verification import _resolver_entidad, _ensure_cache
    cache = _ensure_cache(base)
    cw = ClienteWiki(client=client, min_interval_s=0, sleeper=lambda s: sleeps.append(s))
    ver, info, avisos = _resolver_entidad(cw, nombre="X", tipo="autor", autor_qid=None, cache=cache, now=NOW, refresh=True)
    assert ver.verificado is False
    assert ver.razon == "verificacion_pendiente"
    assert calls["n"] == 3
    assert sleeps == [1.0, 2.0]


def test_two_pass_obra_usa_qid_de_pass1_mismo_run(tmp_path: Path):
    def handler(request: httpx.Request):
        url = str(request.url)
        if "wbsearchentities" in url:
            search = request.url.params.get("search")
            if search == "Murray Rothbard":
                return httpx.Response(200, json={"search": [{"id": "Q297079", "label": "Murray Rothbard"}]})
            if search == "La ética de la libertad":
                return httpx.Response(200, json={"search": [{"id": "Q3822042", "label": "La ética de la libertad"}]})
            return httpx.Response(200, json={"search": []})
        if url.endswith("/entities/items/Q297079"):
            return httpx.Response(200, json={"id": "Q297079", "labels": {"es": "Murray Rothbard"}, "statements": {}})
        if url.endswith("/entities/items/Q3822042"):
            return httpx.Response(200, json={"id": "Q3822042", "labels": {"es": "La ética de la libertad"}, "statements": {"P50": [{"value": {"content": "Q297079"}}]}})
        if "wikipedia.org" in url:
            return httpx.Response(200, json={"query": {"pages": {"1": {"title": "t", "extract": "Texto largo suficiente para ser una frase de prueba real.", "fullurl": "https://es.wikipedia.org/wiki/T", "revisions": [{"timestamp": "2024-01-01T00:00:00Z"}]}}}})
        if "wikiquote.org" in url:
            return httpx.Response(200, json={"query": {"pages": {"9": {"missing": ""}}}})
        return httpx.Response(404, json={})

    base = tmp_path; (base/"00_inbox").mkdir(); (base/"10_docs").mkdir()
    _draft(base / "_meta/queue_drafts/murray-rothbard.md", entidad="Murray Rothbard", tipo="autor")
    _draft(base / "_meta/queue_drafts/etica-libertad.md", entidad="La ética de la libertad", tipo="obra", autor="Murray Rothbard", obras=[])
    # eliminar sección obras mencionadas irrelevante en obra
    p = base / "_meta/queue_drafts/etica-libertad.md"
    t = p.read_text(encoding="utf-8").replace("## Obras mencionadas\n\n- **Man, Economy, and State** — 1962\n\n", "")
    p.write_text(t, encoding="utf-8")

    client = httpx.Client(transport=_mock_transport(handler), headers={"User-Agent": USER_AGENT})
    informe = verificar_terceros(base, aplicar=True, now=NOW, client=client, min_interval_s=0)
    por_nombre = {r.nombre: r for r in informe.resultados}
    assert por_nombre["Murray Rothbard"].verificacion.confianza == "alta"
    vobra = por_nombre["La ética de la libertad"].verificacion
    assert vobra.verificado is True
    assert vobra.confianza == "alta"
    assert vobra.wikidata_qid == "Q3822042"


def test_obra_autor_no_resuelto_max_media(tmp_path: Path):
    def handler(request: httpx.Request):
        url = str(request.url)
        if "wbsearchentities" in url:
            # solo se busca la obra (no hay autor target)
            return httpx.Response(200, json={"search": [{"id": "Q3822042", "label": "La ética de la libertad"}]})
        if url.endswith("/entities/items/Q3822042"):
            return httpx.Response(200, json={"id": "Q3822042", "labels": {"es": "La ética de la libertad"}, "statements": {"P50": [{"value": {"content": "Q297079"}}]}})
        if "wikipedia.org" in url:
            return httpx.Response(200, json={"query": {"pages": {"1": {"title": "t", "extract": "x", "fullurl": "https://es.wikipedia.org/wiki/T", "revisions": [{"timestamp": "2024-01-01T00:00:00Z"}]}}}})
        if "wikiquote.org" in url:
            return httpx.Response(200, json={"query": {"pages": {"9": {"missing": ""}}}})
        return httpx.Response(404, json={})

    base = tmp_path; (base/"00_inbox").mkdir(); (base/"10_docs").mkdir()
    _draft(base / "_meta/queue_drafts/etica-libertad.md", entidad="La ética de la libertad", tipo="obra", autor="Autor Inexistente", obras=[])
    p = base / "_meta/queue_drafts/etica-libertad.md"
    p.write_text(p.read_text(encoding="utf-8").replace("## Obras mencionadas\n\n- **Man, Economy, and State** — 1962\n\n", ""), encoding="utf-8")
    client = httpx.Client(transport=_mock_transport(handler), headers={"User-Agent": USER_AGENT})
    informe = verificar_terceros(base, aplicar=True, now=NOW, client=client, min_interval_s=0)
    v = informe.resultados[0].verificacion
    assert v.verificado is True
    assert v.confianza == "media"
    assert v.razon == "autor_no_resuelto_para_crossref"


def test_fuente_verdad_obras_frontmatter_no_inventa(tmp_path: Path):
    def handler(request: httpx.Request):
        url = str(request.url)
        if "wbsearchentities" in url:
            return httpx.Response(200, json={"search": [{"id": "Q297079", "label": "Murray Rothbard"}]})
        if "/entities/items/Q297079" in url and "statements" not in url:
            return httpx.Response(200, json={"id": "Q297079", "labels": {"es": "Murray Rothbard"}, "statements": {}})
        if "wikipedia" in url or "wikiquote" in url:
            return httpx.Response(200, json={"query": {"pages": {"1": {"missing": ""}}}})
        return httpx.Response(404, json={})

    base = tmp_path; (base/"00_inbox").mkdir(); (base/"10_docs").mkdir()
    # frontmatter sin obras, pero cuerpo menciona una
    _draft(base / "_meta/queue_drafts/mr.md", entidad="Murray Rothbard", tipo="autor", obras=[])
    # el cuerpo ya trae "## Obras mencionadas" con Man, Economy, and State
    client = httpx.Client(transport=_mock_transport(handler), headers={"User-Agent": USER_AGENT})
    informe = verificar_terceros(base, aplicar=True, now=NOW, client=client, min_interval_s=0)
    # no debe haber obras verificadas inventadas
    v = informe.resultados[0].verificacion
    assert v.obras == []
    # debe haber aviso
    assert any("obras en cuerpo no presentes en frontmatter" in a.lower() or "no presentes en frontmatter" in a.lower() for a in informe.avisos)
    # y no se inventaron en el frontmatter
    fm = yaml.safe_load((base / "_meta/queue_drafts/mr.md").read_text(encoding="utf-8").split("---")[1])
    assert fm.get("obras", []) == []


def test_idempotencia_y_preserva_referencias(tmp_path: Path):
    def handler(request: httpx.Request):
        url = str(request.url)
        if "wbsearchentities" in url:
            return httpx.Response(200, json={"search": [{"id": "Q1", "label": "Entidad"}]})
        if "/entities/items/Q1" in url and "statements" not in url:
            return httpx.Response(200, json={"id": "Q1", "labels": {"es": "Entidad"}, "statements": {}})
        if "wikipedia.org" in url:
            return httpx.Response(200, json={"query": {"pages": {"1": {"title": "Entidad", "extract": "Texto.", "fullurl": "https://es.wikipedia.org/wiki/Entidad", "revisions": [{"timestamp": "2024-01-01T00:00:00Z"}]}}}})
        if "wikiquote.org" in url:
            return httpx.Response(200, json={"query": {"pages": {"1": {"title": "Entidad", "extract": "Una cita suficientemente larga para pasar el filtro de longitud minima.", "fullurl": "https://es.wikiquote.org/wiki/Entidad"}}}})
        return httpx.Response(404, json={})

    base = tmp_path; (base/"00_inbox").mkdir(); (base/"10_docs").mkdir()
    _draft(base / "_meta/queue_drafts/e.md", entidad="Entidad", tipo="concepto", obras=[])
    p = base / "_meta/queue_drafts/e.md"
    p.write_text(p.read_text(encoding="utf-8").replace("## Obras mencionadas\n\n- **Man, Economy, and State** — 1962\n\n", ""), encoding="utf-8")
    client = httpx.Client(transport=_mock_transport(handler), headers={"User-Agent": USER_AGENT})
    verificar_terceros(base, aplicar=True, now=NOW, client=client, min_interval_s=0)
    once = p.read_text(encoding="utf-8")
    verificar_terceros(base, aplicar=True, now=NOW, client=client, min_interval_s=0)
    twice = p.read_text(encoding="utf-8")
    assert once == twice
    assert "## Referencias" in twice
    assert twice.count("## Frases destacadas") == 1
    assert twice.count("## Fuentes externas") == 1
    # referencias byte-preserved respecto al contenido
    assert "- ref interna" in twice


def test_rerun_sin_quotes_preserva_frases(tmp_path: Path):
    # primer run con quotes
    state = {"quotes": True}

    def handler(request: httpx.Request):
        url = str(request.url)
        if "wbsearchentities" in url:
            return httpx.Response(200, json={"search": [{"id": "Q1", "label": "Entidad"}]})
        if "/entities/items/Q1" in url and "statements" not in url:
            return httpx.Response(200, json={"id": "Q1", "labels": {"es": "Entidad"}, "statements": {}})
        if "wikipedia.org" in url:
            return httpx.Response(200, json={"query": {"pages": {"1": {"title": "Entidad", "extract": "Texto.", "fullurl": "https://es.wikipedia.org/wiki/Entidad", "revisions": [{"timestamp": "2024-01-01T00:00:00Z"}]}}}})
        if "wikiquote.org" in url:
            if state["quotes"]:
                return httpx.Response(200, json={"query": {"pages": {"1": {"title": "Entidad", "extract": "Una cita suficientemente larga para pasar el filtro de longitud minima.", "fullurl": "https://es.wikiquote.org/wiki/Entidad"}}}})
            return httpx.Response(200, json={"query": {"pages": {"1": {"missing": ""}}}})
        return httpx.Response(404, json={})

    base = tmp_path; (base/"00_inbox").mkdir(); (base/"10_docs").mkdir()
    _draft(base / "_meta/queue_drafts/e.md", entidad="Entidad", tipo="concepto", obras=[])
    p = base / "_meta/queue_drafts/e.md"
    p.write_text(p.read_text(encoding="utf-8").replace("## Obras mencionadas\n\n- **Man, Economy, and State** — 1962\n\n", ""), encoding="utf-8")
    client = httpx.Client(transport=_mock_transport(handler), headers={"User-Agent": USER_AGENT})
    verificar_terceros(base, aplicar=True, now=NOW, client=client, min_interval_s=0)
    once = p.read_text(encoding="utf-8")
    assert "## Frases destacadas" in once
    # segundo run sin quotes
    state["quotes"] = False
    verificar_terceros(base, aplicar=True, now=NOW, client=client, min_interval_s=0, refresh=True)
    twice = p.read_text(encoding="utf-8")
    assert "## Frases destacadas" in twice
    assert "Una cita suficientemente larga" in twice


def test_placement_sin_referencias(tmp_path: Path):
    def handler(request: httpx.Request):
        url = str(request.url)
        if "wbsearchentities" in url:
            return httpx.Response(200, json={"search": [{"id": "Q1", "label": "Entidad"}]})
        if "/entities/items/Q1" in url and "statements" not in url:
            return httpx.Response(200, json={"id": "Q1", "labels": {"es": "Entidad"}, "statements": {}})
        if "wikipedia.org" in url:
            return httpx.Response(200, json={"query": {"pages": {"1": {"title": "Entidad", "extract": "Texto.", "fullurl": "https://es.wikipedia.org/wiki/Entidad", "revisions": [{"timestamp": "2024-01-01T00:00:00Z"}]}}}})
        if "wikiquote.org" in url:
            return httpx.Response(200, json={"query": {"pages": {"1": {"title": "Entidad", "extract": "Una cita suficientemente larga para pasar el filtro de longitud minima.", "fullurl": "https://es.wikiquote.org/wiki/Entidad"}}}})
        return httpx.Response(404, json={})

    base = tmp_path; (base/"00_inbox").mkdir(); (base/"10_docs").mkdir()
    # perfil sin Referencias (perfil libre)
    perfiles = base / "_meta" / "perfiles"
    perfiles.mkdir(parents=True)
    p = perfiles / "entidad.md"
    p.write_text("---\nentidad: Entidad\ntipo: concepto\n---\n\n## Resumen\n\nTexto.\n", encoding="utf-8")
    client = httpx.Client(transport=_mock_transport(handler), headers={"User-Agent": USER_AGENT})
    verificar_terceros(base, aplicar=True, now=NOW, client=client, min_interval_s=0)
    texto = p.read_text(encoding="utf-8")
    assert "## Frases destacadas" in texto
    assert "## Fuentes externas" in texto
    # sin referencias, Frases va antes de Fuentes externas (o al final) pero no se crea Referencias
    assert "## Referencias" not in texto
    assert texto.index("## Frases destacadas") < texto.index("## Fuentes externas")


def test_statements_fail_after_search_ok_conserva_qid(tmp_path: Path):
    def handler(request: httpx.Request):
        url = str(request.url)
        if "wbsearchentities" in url:
            return httpx.Response(200, json={"search": [{"id": "Q99", "label": "Entidad"}]})
        if "/entities/items/Q99" in url:
            return httpx.Response(500, json={"error": "boom"})
        if "wikipedia" in url or "wikiquote" in url:
            return httpx.Response(200, json={"query": {"pages": {"1": {"missing": ""}}}})
        return httpx.Response(404, json={})

    base = tmp_path; (base/"00_inbox").mkdir(); (base/"10_docs").mkdir()
    _draft(base / "_meta/queue_drafts/e.md", entidad="Entidad", tipo="autor", obras=[])
    p = base / "_meta/queue_drafts/e.md"
    p.write_text(p.read_text(encoding="utf-8").replace("## Obras mencionadas\n\n- **Man, Economy, and State** — 1962\n\n", ""), encoding="utf-8")
    client = httpx.Client(transport=_mock_transport(handler), headers={"User-Agent": USER_AGENT})
    informe = verificar_terceros(base, aplicar=True, now=NOW, client=client, min_interval_s=0)
    v = informe.resultados[0].verificacion
    assert v.verificado is True
    assert v.wikidata_qid == "Q99"
    assert v.obras_no_verificadas is True


def test_cache_hit_no_http(tmp_path: Path):
    calls = {"n": 0}

    def handler(request: httpx.Request):
        calls["n"] += 1
        url = str(request.url)
        if "wbsearchentities" in url:
            return httpx.Response(200, json={"search": [{"id": "Q1", "label": "Entidad"}]})
        if "/entities/items/Q1" in url and "statements" not in url:
            return httpx.Response(200, json={"id": "Q1", "labels": {"es": "Entidad"}, "statements": {}})
        if "wikipedia" in url or "wikiquote" in url:
            return httpx.Response(200, json={"query": {"pages": {"1": {"missing": ""}}}})
        return httpx.Response(404, json={})

    base = tmp_path; (base/"00_inbox").mkdir(); (base/"10_docs").mkdir()
    _draft(base / "_meta/queue_drafts/e.md", entidad="Entidad", tipo="autor", obras=[])
    p = base / "_meta/queue_drafts/e.md"
    p.write_text(p.read_text(encoding="utf-8").replace("## Obras mencionadas\n\n- **Man, Economy, and State** — 1962\n\n", ""), encoding="utf-8")
    client = httpx.Client(transport=_mock_transport(handler), headers={"User-Agent": USER_AGENT})
    verificar_terceros(base, aplicar=True, now=NOW, client=client, min_interval_s=0)
    first = calls["n"]
    # segunda corrida: debe usar cache de entidad (no llamar wbsearchentities ni entity). Wikipedia/wikiquote sí pueden llamarse,
    # pero el search no debe repetirse. Comprobamos que no hay wbsearchentities extra.
    # Para simplificar, contamos wbsearchentities.
    calls["search"] = 0

    def handler2(request: httpx.Request):
        url = str(request.url)
        if "wbsearchentities" in url:
            calls["search"] += 1
        return handler(request)
    client2 = httpx.Client(transport=_mock_transport(handler2), headers={"User-Agent": USER_AGENT})
    verificar_terceros(base, aplicar=True, now=NOW, client=client2, min_interval_s=0)
    assert calls.get("search", 0) == 0
