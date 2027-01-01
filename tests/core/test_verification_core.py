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


def test_entity_matching_tabla_trazas(tmp_path: Path):
    """Spec core-verification/cli-layer: matching bidireccional --entity."""
    from core.verification import _coincide_entidad, _listar_targets

    base = tmp_path
    (base / "_meta/queue_drafts").mkdir(parents=True)
    (base / "_meta/perfiles").mkdir(parents=True)

    def mk(rel: str, entidad: str | None, tipo: str = "concepto", variantes=None):
        fm = {"tipo": tipo, "estado": "pendiente_revision"}
        if entidad is not None:
            fm["entidad"] = entidad
        if variantes is not None:
            fm["variantes"] = variantes
        p = base / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        cuerpo = yaml.safe_dump(fm, allow_unicode=True, sort_keys=False)
        p.write_text(f"---\n{cuerpo}---\n\n## Resumen\n\nx\n", encoding="utf-8")
        return p

    mk("_meta/queue_drafts/murray-n-rothbard.md", "Murray N. Rothbard", "autor")
    mk("_meta/queue_drafts/huerta-de-soto.md", "Huerta de Soto", "autor")
    mk("_meta/queue_drafts/david.md", None, "autor")
    mk("_meta/queue_drafts/solo-variantes.md", "Nombre Distinto", "autor", variantes=["Murray Rothbard"])

    # Murray Rothbard (2) vs murray-n-rothbard (3) => filtro→slug ✓ (bug observado)
    assert _coincide_entidad("Murray Rothbard", {"entidad": "Murray N. Rothbard", "tipo": "autor"}, "murray-n-rothbard") is True
    # Jesús Huerta de Soto (3) vs huerta-de-soto (2) => slug→filtro ✓
    assert _coincide_entidad("Jesús Huerta de Soto", {"entidad": "Huerta de Soto", "tipo": "autor"}, "huerta-de-soto") is True
    # igualdad exacta por entidad
    assert _coincide_entidad("Huerta de Soto", {"entidad": "Huerta de Soto", "tipo": "autor"}, "huerta-de-soto") is True
    # Murray (1 token) no matchea por subsecuencia
    assert _coincide_entidad("Murray", {"entidad": "Murray N. Rothbard", "tipo": "autor"}, "murray-n-rothbard") is False
    # orden invertido
    assert _coincide_entidad("rothbard murray", {"entidad": "Murray N. Rothbard", "tipo": "autor"}, "murray-n-rothbard") is False
    # igualdad exacta slug 1 token (sin mínimo)
    assert _coincide_entidad("david", {"tipo": "autor"}, "david") is True
    # slug 1 token no matchea filtro largo por subsecuencia
    assert _coincide_entidad("Jesus David", {"tipo": "autor"}, "david") is False
    # match por variantes cuando entidad difiere
    assert _coincide_entidad("Murray Rothbard", {"entidad": "Nombre Distinto", "tipo": "autor", "variantes": ["Murray Rothbard"]}, "solo-variantes") is True

    # _listar_targets integra el filtro
    sel = _listar_targets(base, "Murray Rothbard")
    nombres = sorted(p.name for p in sel)
    assert "murray-n-rothbard.md" in nombres
    assert "solo-variantes.md" in nombres
    assert "huerta-de-soto.md" not in nombres

    # 0 matches -> lista vacía
    assert _listar_targets(base, "No Existe Nadie") == []


def test_listar_targets_n_multiples(tmp_path: Path):
    """N>1 matches => todos seleccionados."""
    from core.verification import _listar_targets

    base = tmp_path
    for name, entidad in [
        ("huerta-de-soto.md", "Huerta de Soto"),
        ("jesus-huerta-de-soto.md", "Jesus Huerta de Soto"),
    ]:
        p = base / "_meta/queue_drafts" / name
        p.parent.mkdir(parents=True, exist_ok=True)
        fm = {"entidad": entidad, "tipo": "autor", "estado": "pendiente_revision"}
        p.write_text(f"---\n{yaml.safe_dump(fm, allow_unicode=True, sort_keys=False)}---\n\n## Resumen\n\nx\n", encoding="utf-8")
    sel = _listar_targets(base, "Huerta de Soto")
    assert len(sel) == 2


# --- progress events (add-verify-progress) ---


def _handler_rothbard(request: httpx.Request):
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


def _client(handler=_handler_rothbard):
    return httpx.Client(transport=_mock_transport(handler), headers={"User-Agent": USER_AGENT})


def test_progress_p1_p2_secuencia_y_orden(tmp_path: Path):
    base = tmp_path
    (base / "00_inbox").mkdir(); (base / "10_docs").mkdir()
    # targets order: drafts then perfiles, each sorted. Create: autor draft, obra draft, concepto draft.
    _draft(base / "_meta/queue_drafts/aaa-autor.md", entidad="A Autor", tipo="autor")
    _draft(base / "_meta/queue_drafts/bbb-obra.md", entidad="B Obra", tipo="obra")
    _draft(base / "_meta/queue_drafts/ccc-concepto.md", entidad="C Concepto", tipo="concepto")

    def handler(request: httpx.Request):
        url = str(request.url)
        if "wbsearchentities" in url:
            q = request.url.params.get("search", "")
            qid = "Q1" if "Autor" in q else "Q2" if "Obra" in q else "Q3"
            return httpx.Response(200, json={"search": [{"id": qid, "label": q}]})
        if "/entities/items/" in url and "statements" not in url:
            qid = url.split("/items/")[-1].split(".")[0]
            return httpx.Response(200, json={"id": qid, "labels": {"es": qid}, "statements": {}})
        if "wikipedia.org" in url:
            return httpx.Response(200, json={"query": {"pages": {"1": {"title": "T", "extract": "E.", "fullurl": "https://es.wikipedia.org/wiki/T", "revisions": [{"timestamp": "2024-01-01T00:00:00Z"}]}}}})
        if "wikiquote.org" in url:
            return httpx.Response(200, json={"query": {"pages": {"1": {"missing": ""}}}})
        return httpx.Response(404, json={})

    eventos = []
    verificar_terceros(base, aplicar=False, now=NOW, client=_client(handler), min_interval_s=0, progress_hook=eventos.append)

    resol = [e for e in eventos if e.etapa == "resolviendo"]
    apl = [e for e in eventos if e.etapa == "aplicando"]
    assert len(resol) == 3
    assert [(e.x, e.y, e.entidad) for e in resol] == [(1, 3, "A Autor"), (2, 3, "C Concepto"), (3, 3, "B Obra")]
    # apply in targets order (aaa, bbb, ccc)
    assert [(e.x, e.y, e.entidad) for e in apl if e.obras_k is None or e.obras_k == 0] == [(1, 3, "A Autor"), (2, 3, "B Obra"), (3, 3, "C Concepto")]
    # cada archivo aparece una vez como x en apply
    assert [e.x for e in apl if (e.obras_k is None or e.obras_k == 0)] == [1, 2, 3]


def test_progress_p3_dry_run_y_apply_identicos(tmp_path: Path):
    base = tmp_path
    (base / "00_inbox").mkdir(); (base / "10_docs").mkdir()
    _draft(base / "_meta/queue_drafts/a.md", entidad="Murray Rothbard", tipo="autor")

    def run(aplicar: bool):
        # refresh para que no dependa de cache entre corridas
        ev = []
        verificar_terceros(base, aplicar=aplicar, refresh=True, now=NOW, client=_client(), min_interval_s=0, progress_hook=ev.append)
        return [(e.etapa, e.x, e.y, e.entidad, e.obras_k, e.obras_n) for e in ev]

    assert run(False) == run(True)


def test_progress_p4_sin_targets_no_eventos(tmp_path: Path):
    base = tmp_path
    (base / "00_inbox").mkdir(); (base / "10_docs").mkdir()
    ev = []
    verificar_terceros(base, aplicar=False, now=NOW, client=_client(), min_interval_s=0, progress_hook=ev.append)
    assert ev == []


def test_progress_p5_sin_frontmatter_excluido(tmp_path: Path):
    base = tmp_path
    (base / "00_inbox").mkdir(); (base / "10_docs").mkdir()
    _draft(base / "_meta/queue_drafts/bueno.md", entidad="Murray Rothbard", tipo="autor")
    p = base / "_meta/queue_drafts/malo.md"
    p.write_text("sin frontmatter\n", encoding="utf-8")
    ev = []
    informe = verificar_terceros(base, aplicar=False, now=NOW, client=_client(), min_interval_s=0, progress_hook=ev.append)
    assert [e.entidad for e in ev] == ["Murray Rothbard", "Murray Rothbard"]  # resolviendo + aplicando
    assert any("sin frontmatter" in a for a in informe.avisos)


def test_progress_p6_tipo_no_reconocido_excluido(tmp_path: Path):
    base = tmp_path
    (base / "00_inbox").mkdir(); (base / "10_docs").mkdir()
    _draft(base / "_meta/queue_drafts/bueno.md", entidad="Murray Rothbard", tipo="autor")
    raro = base / "_meta/queue_drafts/raro.md"
    raro.write_text("---\nentidad: Raro\ntipo: revista\n---\n\nCuerpo\n", encoding="utf-8")
    ev = []
    verificar_terceros(base, aplicar=False, now=NOW, client=_client(), min_interval_s=0, progress_hook=ev.append)
    assert all(e.entidad != "Raro" for e in ev)
    assert all(e.y == 1 for e in ev)


def test_progress_p7_entity_filtra_y(tmp_path: Path):
    base = tmp_path
    (base / "00_inbox").mkdir(); (base / "10_docs").mkdir()
    _draft(base / "_meta/queue_drafts/a.md", entidad="Murray Rothbard", tipo="autor")
    _draft(base / "_meta/queue_drafts/b.md", entidad="Otro Autor", tipo="autor")
    ev = []
    verificar_terceros(base, aplicar=False, now=NOW, client=_client(), min_interval_s=0, progress_hook=ev.append, entidad="murray-rothbard")
    assert all(e.y == 1 for e in ev)
    assert [e.entidad for e in ev] == ["Murray Rothbard", "Murray Rothbard"]


def test_progress_p8_fallback_stem(tmp_path: Path):
    base = tmp_path
    (base / "00_inbox").mkdir(); (base / "10_docs").mkdir()
    # frontmatter sin 'entidad' pero parseable? PerfilDraft requiere entidad; usamos un archivo de perfil libre
    p = base / "_meta/perfiles/sin-entidad.md"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("---\ntipo: concepto\n---\n\nTexto\n", encoding="utf-8")
    ev = []
    verificar_terceros(base, aplicar=False, now=NOW, client=_client(), min_interval_s=0, progress_hook=ev.append)
    assert ev[0].entidad == "sin-entidad"


def test_progress_p9_determinismo(tmp_path: Path):
    base = tmp_path
    (base / "00_inbox").mkdir(); (base / "10_docs").mkdir()
    _draft(base / "_meta/queue_drafts/a.md", entidad="Murray Rothbard", tipo="autor")
    _draft(base / "_meta/queue_drafts/b.md", entidad="Otro", tipo="concepto")

    def run():
        ev = []
        verificar_terceros(base, aplicar=False, refresh=True, now=NOW, client=_client(), min_interval_s=0, progress_hook=ev.append)
        return [(e.etapa, e.x, e.y, e.entidad, e.obras_k, e.obras_n) for e in ev]

    assert run() == run()


def test_progress_p10_sin_hook_comportamiento_identico(tmp_path: Path):
    base = tmp_path
    (base / "00_inbox").mkdir(); (base / "10_docs").mkdir()
    _draft(base / "_meta/queue_drafts/a.md", entidad="Murray Rothbard", tipo="autor")
    sin_hook = verificar_terceros(base, aplicar=False, now=NOW, client=_client(), min_interval_s=0)
    # segunda corrida con hook no debe cambiar resultados
    base2 = tmp_path / "b"
    (base2 / "00_inbox").mkdir(parents=True); (base2 / "10_docs").mkdir(parents=True)
    _draft(base2 / "_meta/queue_drafts/a.md", entidad="Murray Rothbard", tipo="autor")
    ev = []
    con_hook = verificar_terceros(base2, aplicar=False, now=NOW, client=_client(), min_interval_s=0, progress_hook=ev.append)
    assert len(sin_hook.resultados) == len(con_hook.resultados) == 1
    assert sin_hook.resultados[0].accion == con_hook.resultados[0].accion
    assert sin_hook.resultados[0].nombre == con_hook.resultados[0].nombre
    assert len(ev) == 2  # resolviendo + aplicando


def test_progress_p11_obras_subeventos(tmp_path: Path):
    base = tmp_path
    (base / "00_inbox").mkdir(); (base / "10_docs").mkdir()
    _draft(
        base / "_meta/queue_drafts/autor.md",
        entidad="Murray Rothbard",
        tipo="autor",
        obras=[
            {"titulo": "Man, Economy, and State"},
            {"titulo": "The Ethics of Liberty"},
        ],
    )

    def handler(request: httpx.Request):
        url = str(request.url)
        if "wbsearchentities" in url:
            q = request.url.params.get("search", "")
            if "Rothbard" in q:
                return httpx.Response(200, json={"search": [{"id": "Q297079", "label": "Murray Rothbard"}]})
            return httpx.Response(200, json={"search": [{"id": "Q999", "label": q}]})
        if "/entities/items/" in url and "statements" not in url:
            qid = url.split("/items/")[-1].split(".")[0]
            return httpx.Response(200, json={"id": qid, "labels": {"es": qid}, "statements": {}})
        if "wikipedia.org" in url:
            return httpx.Response(200, json={"query": {"pages": {"1": {"title": "T", "extract": "E.", "fullurl": "https://es.wikipedia.org/wiki/T", "revisions": [{"timestamp": "2024-01-01T00:00:00Z"}]}}}})
        if "wikiquote.org" in url:
            return httpx.Response(200, json={"query": {"pages": {"1": {"missing": ""}}}})
        return httpx.Response(404, json={})

    ev = []
    verificar_terceros(base, aplicar=False, now=NOW, client=_client(handler), min_interval_s=0, progress_hook=ev.append)
    apl = [e for e in ev if e.etapa == "aplicando"]
    # k=0,1,2
    assert [(e.obras_k, e.obras_n) for e in apl] == [(0, 2), (1, 2), (2, 2)]
    assert all(e.x == 1 and e.y == 1 for e in apl)


def test_progress_p12_sin_obras_evento_unico(tmp_path: Path):
    base = tmp_path
    (base / "00_inbox").mkdir(); (base / "10_docs").mkdir()
    _draft(base / "_meta/queue_drafts/a.md", entidad="Murray Rothbard", tipo="autor")  # sin obras
    ev = []
    verificar_terceros(base, aplicar=False, now=NOW, client=_client(), min_interval_s=0, progress_hook=ev.append)
    apl = [e for e in ev if e.etapa == "aplicando"]
    assert len(apl) == 1
    assert apl[0].obras_k is None and apl[0].obras_n is None
