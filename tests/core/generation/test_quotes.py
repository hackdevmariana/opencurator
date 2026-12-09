"""Tests for ``core.generation.quotes``.

Spec: openspec/changes/add-generate-quotes/specs/core-generation/spec.md
"""

import json
from datetime import datetime, timezone
from pathlib import Path

import pytest

from core.generation.quotes import (
    MAX_CITAS,
    MAX_INTENTOS_EXTRACCION,
    TAMANO_CHUNK,
    Cita,
    _dividir_en_chunks,
    _extraer_items,
    _limpiar_cita,
    cita_util,
    extraer_citas_libro,
    extraer_citas_tema,
    renderizar_citas,
    verificar_cita_textual,
)
from core.generation.split import dividir_en_capitulos
from core.ingestion.assembler import ensamblar_documento
from schemas.documento import DocumentoMetadata

CITA_INICIO = (
    "La acción humana es el punto de partida de toda la economía y de todas "
    "las decisiones que tomamos cada día en el mercado libre"
)
CITA_FINAL = (
    "El mercado libre coordina de forma espontánea los planes de millones de "
    "personas que no se conocen entre sí y persiguen fines distintos sin "
    "necesidad de un director central"
)
CITA_INVENTADA = (
    "Esta frase inventada no aparece en el cuerpo del documento y por eso debe "
    "ser descartada por la verificación textual estricta de las citas"
)
CITA_CAP_UNO = (
    "El primer capítulo explica que toda acción humana es una elección "
    "deliberada entre medios escasos que buscan fines considerados valiosos "
    "por quien actúa"
)
CITA_CAP_DOS = (
    "El segundo capítulo describe cómo el mercado libre coordina los planes "
    "individuales de millones de personas sin necesidad de ningún director "
    "central que los ordene"
)
CITA_CUERPO = (
    "La acción humana importa porque convierte los fines que perseguimos en "
    "planes concretos que transforman el mundo que nos rodea cada día"
)
CITA_LIBERTAD = (
    "La libertad importa porque permite que cada persona persiga sus propios "
    "fines sin que otros le impongan por la fuerza un plan de vida ajeno"
)
CITA_TEMA_INVENTADA = (
    "Una frase inventada sobre la libertad que no aparece en ningún documento "
    "y que debe caer en la verificación textual estricta del curador"
)
CITA_ATRIB = (
    "La libertad de elegir y actuar sin coaccion es la base de toda sociedad "
    "abierta y prospera para todos"
)
CITA_LEJOS = (
    "El mercado coordina los planes de millones de personas que buscan fines "
    "distintos sin necesidad de un director central que los ordene"
)
CITA_CORTA = "La acción humana importa."


def _cita_n(indice: int) -> str:
    return (
        f"cita numero {indice} con la longitud suficiente para superar el "
        "umbral minimo de palabras y de caracteres que exige el filtro de "
        "citas utiles del curador automatico"
    )


def _escribir_doc(
    directorio: Path,
    titulo: str,
    cuerpo: str,
    autor: list[str] | None = None,
    doc_id: str | None = None,
) -> Path:
    propuestos: dict = {
        "titulo": titulo,
        "tags": [],
        "conceptos": [],
        "resumen": "Resumen.",
    }
    if autor is not None:
        propuestos["autor"] = autor
    doc = ensamblar_documento(
        cuerpo,
        propuestos,
        {"id": DocumentoMetadata.generar_id(titulo), "tipo": "pdf", "archivo_original": "origen.pdf"},
    )
    if doc_id is not None:
        doc.id = doc_id
    destino = directorio / f"{doc.id}.md"
    destino.write_text(doc.to_markdown(cuerpo), encoding="utf-8")
    return destino


@pytest.fixture
def proyecto(tmp_path: Path) -> Path:
    (tmp_path / "00_inbox").mkdir()
    (tmp_path / "10_docs").mkdir()
    (tmp_path / "_meta").mkdir()
    return tmp_path


class FakeLibro:
    """Returns canned quote arrays and records every prompt."""

    def __init__(self, respuestas):
        self.respuestas = respuestas
        self.prompts: list[str] = []

    def generar(self, prompt: str) -> str:
        self.prompts.append(prompt)
        indice = min(len(self.prompts) - 1, len(self.respuestas) - 1)
        return self.respuestas[indice]


class FakeTema:
    def __init__(self, respuesta):
        self.respuesta = respuesta
        self.prompts: list[str] = []

    def generar(self, prompt: str) -> str:
        self.prompts.append(prompt)
        return self.respuesta


class FakeTemaSecuencial(FakeTema):
    """Returns one canned answer per call, repeating the last one."""

    def __init__(self, respuestas):
        super().__init__(respuestas[0])
        self.respuestas = respuestas

    def generar(self, prompt: str) -> str:
        self.prompts.append(prompt)
        indice = min(len(self.prompts) - 1, len(self.respuestas) - 1)
        return self.respuestas[indice]


# --- verificación textual ---------------------------------------------------


def test_cita_literal_con_espacios_y_saltos_pasa():
    cuerpo = "La acción humana es el\npunto   de partida."
    assert verificar_cita_textual("La acción humana es el punto de partida.", cuerpo)


def test_parafraseo_falla():
    cuerpo = "La acción humana es el punto de partida."
    assert not verificar_cita_textual("La acción humana es el inicio.", cuerpo)


def test_mayusculas_y_acentos_se_comparan_literalmente():
    cuerpo = "La acción humana."
    assert not verificar_cita_textual("Accion humana", cuerpo)
    assert not verificar_cita_textual("La accion humana", cuerpo)
    assert verificar_cita_textual("La acción humana", cuerpo)


# --- chunking y extracción de libro ----------------------------------------


def test_chunks_con_solape_y_cuerpo_corto():
    assert _dividir_en_chunks("") == []
    assert _dividir_en_chunks("texto corto") == ["texto corto"]
    chunks = _dividir_en_chunks("x" * (TAMANO_CHUNK * 2))
    assert len(chunks) == 3
    assert all(len(chunk) <= TAMANO_CHUNK for chunk in chunks)


def test_extraccion_de_libro_una_llamada_por_chunk(proyecto: Path):
    relleno = "relleno " * 1500
    cuerpo = f"{CITA_INICIO} {relleno} {CITA_FINAL}"
    _escribir_doc(
        proyecto / "00_inbox", "La Acción Humana", cuerpo, autor=["Ludwig von Mises"]
    )
    respuesta = json.dumps([CITA_INICIO, CITA_FINAL, CITA_INVENTADA])
    llm = FakeLibro([respuesta])

    citas = extraer_citas_libro(proyecto, "la-accion-humana", llm)

    assert len(llm.prompts) == len(_dividir_en_chunks(cuerpo)) > 1
    assert [cita.texto for cita in citas] == [CITA_INICIO, CITA_FINAL]
    assert all(cita.documento_id == "la-accion-humana" for cita in citas)
    assert all(cita.documento_titulo == "La Acción Humana" for cita in citas)
    assert all(cita.autor == "Ludwig von Mises" for cita in citas)
    assert all(cita.ruta.name == "la-accion-humana.md" for cita in citas)


def test_extraccion_de_libro_deduplica_y_capa_a_quince(proyecto: Path):
    cuerpo = " ".join(_cita_n(i) for i in range(20))
    _escribir_doc(proyecto / "00_inbox", "Libro", cuerpo)
    respuesta = json.dumps([_cita_n(i) for i in range(20)])
    llm = FakeLibro([respuesta, respuesta])

    citas = extraer_citas_libro(proyecto, "libro", llm)

    assert len(citas) == MAX_CITAS
    assert citas[0].texto == _cita_n(0)
    assert citas[-1].texto == _cita_n(MAX_CITAS - 1)
    assert citas[0].autor is None


def test_extraccion_de_libro_reintenta_si_no_hay_candidatas(proyecto: Path):
    _escribir_doc(proyecto / "00_inbox", "Libro", CITA_CUERPO)
    llm = FakeLibro(["no tengo citas", json.dumps([CITA_CUERPO])])

    citas = extraer_citas_libro(proyecto, "libro", llm)

    assert len(llm.prompts) == 2
    assert [cita.texto for cita in citas] == [CITA_CUERPO]


def test_extraccion_de_libro_no_reintenta_una_parafrasis_parseada(proyecto: Path):
    _escribir_doc(proyecto / "00_inbox", "Libro", CITA_CUERPO)
    llm = FakeLibro([json.dumps([CITA_INVENTADA])])

    assert extraer_citas_libro(proyecto, "libro", llm) == []
    assert len(llm.prompts) == 1


def test_extraccion_de_libro_documento_inexistente(proyecto: Path):
    with pytest.raises(FileNotFoundError, match="No existe el documento"):
        extraer_citas_libro(proyecto, "no-existe", FakeLibro(["[]"]))


def test_extraccion_de_libro_propaga_el_fallo_del_llm(proyecto: Path):
    _escribir_doc(proyecto / "00_inbox", "Libro", "Un cuerpo cualquiera.")

    class Explota:
        def generar(self, prompt: str) -> str:
            raise RuntimeError("fallo simulado")

    with pytest.raises(RuntimeError, match="fallo simulado"):
        extraer_citas_libro(proyecto, "libro", Explota())


# --- capítulos -----------------------------------------------------------------


def test_extraccion_de_libro_usa_los_capitulos(proyecto: Path):
    _escribir_doc(
        proyecto / "00_inbox",
        "Libro",
        f"Capítulo 1\n{CITA_CAP_UNO}\nCapítulo 2\n{CITA_CAP_DOS}\n",
    )
    dividir_en_capitulos(proyecto, "libro", "heuristica")
    llm = FakeLibro([json.dumps([CITA_CAP_UNO, CITA_CAP_DOS])])

    citas = extraer_citas_libro(proyecto, "libro", llm)

    assert len(llm.prompts) == 2
    assert [cita.texto for cita in citas] == [CITA_CAP_UNO, CITA_CAP_DOS]
    assert [cita.documento_id for cita in citas] == [
        "libro-cap-01",
        "libro-cap-02",
    ]
    assert citas[0].documento_titulo == "Libro — Capítulo 1"


def test_carpeta_de_capitulos_vacia_usa_el_chunking(proyecto: Path):
    _escribir_doc(proyecto / "00_inbox", "Libro", CITA_CUERPO)
    (proyecto / "00_inbox" / "libro").mkdir()
    llm = FakeLibro([json.dumps([CITA_CUERPO])])

    citas = extraer_citas_libro(proyecto, "libro", llm)

    assert len(llm.prompts) == 1
    assert [cita.documento_id for cita in citas] == ["libro"]


def test_sin_carpeta_de_capitulos_usa_el_cuerpo_completo(proyecto: Path):
    _escribir_doc(proyecto / "00_inbox", "Libro", CITA_CUERPO)
    llm = FakeLibro([json.dumps([CITA_CUERPO])])

    citas = extraer_citas_libro(proyecto, "libro", llm)

    assert len(llm.prompts) == 1
    assert len(citas) == 1


# --- extracción por tema ----------------------------------------------------


def test_extraccion_de_tema_verifica_y_deduplica(proyecto: Path):
    _escribir_doc(
        proyecto / "00_inbox",
        "Alfa",
        f"{CITA_LIBERTAD} Otra frase.",
        doc_id="doc-a",
    )
    _escribir_doc(
        proyecto / "10_docs",
        "Beta",
        f"{CITA_LIBERTAD} Más texto.",
        doc_id="doc-b",
    )
    respuesta = json.dumps(
        [
            {"texto": CITA_LIBERTAD, "documento_id": "doc-a"},
            {"texto": CITA_LIBERTAD, "documento_id": "doc-b"},
            {"texto": CITA_LIBERTAD, "documento_id": "doc-inexistente"},
            {"texto": CITA_TEMA_INVENTADA, "documento_id": "doc-b"},
        ]
    )
    llm = FakeTema(respuesta)

    citas = extraer_citas_tema(proyecto, "libertad", llm)

    assert len(llm.prompts) == 1
    assert "doc-a" in llm.prompts[0] and "doc-b" in llm.prompts[0]
    assert len(citas) == 1
    assert citas[0].texto == CITA_LIBERTAD
    assert citas[0].documento_id == "doc-a"


def test_extraccion_de_tema_atribuye_cadenas_por_snippet(proyecto: Path):
    _escribir_doc(
        proyecto / "00_inbox",
        "Alfa",
        f"{CITA_ATRIB} {CITA_LEJOS} Texto extra.",
        doc_id="doc-a",
    )
    _escribir_doc(
        proyecto / "10_docs",
        "Beta",
        "Otra discusión sobre la libertad que no incluye la cita atribuible.",
        doc_id="doc-b",
    )
    respuesta = json.dumps([CITA_ATRIB, CITA_LEJOS])
    llm = FakeTema(respuesta)

    citas = extraer_citas_tema(proyecto, "libertad", llm)

    assert [cita.texto for cita in citas] == [CITA_ATRIB]
    assert citas[0].documento_id == "doc-a"


def test_extraccion_de_tema_sin_resultados_no_llama_al_llm(proyecto: Path):
    _escribir_doc(proyecto / "00_inbox", "Alfa", "Texto sin la palabra buscada.")
    llm = FakeTema("[]")

    assert extraer_citas_tema(proyecto, "inexistente", llm) == []
    assert llm.prompts == []


def test_extraccion_de_tema_reintenta_hasta_verificar(proyecto: Path):
    _escribir_doc(
        proyecto / "00_inbox",
        "Alfa",
        f"{CITA_LIBERTAD} Otra frase.",
        doc_id="doc-a",
    )
    parafraseo = json.dumps(
        [{"texto": CITA_TEMA_INVENTADA, "documento_id": "doc-a"}]
    )
    literal = json.dumps([{"texto": CITA_LIBERTAD, "documento_id": "doc-a"}])
    llm = FakeTemaSecuencial([parafraseo, literal])

    citas = extraer_citas_tema(proyecto, "libertad", llm)

    assert len(llm.prompts) == 2
    assert [cita.texto for cita in citas] == [CITA_LIBERTAD]


def test_extraccion_de_tema_reintenta_tras_error_de_parseo(proyecto: Path):
    _escribir_doc(
        proyecto / "00_inbox",
        "Alfa",
        f"{CITA_LIBERTAD} Otra frase.",
        doc_id="doc-a",
    )
    literal = json.dumps([{"texto": CITA_LIBERTAD, "documento_id": "doc-a"}])
    llm = FakeTemaSecuencial(["no tengo citas", literal])

    citas = extraer_citas_tema(proyecto, "libertad", llm)

    assert len(llm.prompts) == 2
    assert [cita.texto for cita in citas] == [CITA_LIBERTAD]


def test_extraccion_de_tema_propaga_el_error_tras_los_intentos(proyecto: Path):
    _escribir_doc(proyecto / "00_inbox", "Alfa", f"{CITA_LIBERTAD} Otra frase.")
    llm = FakeTema("no tengo citas")

    with pytest.raises(ValueError, match="array JSON"):
        extraer_citas_tema(proyecto, "libertad", llm)

    assert len(llm.prompts) == MAX_INTENTOS_EXTRACCION


# --- filtro de longitud -----------------------------------------------------


def test_cita_util_exige_palabras_y_caracteres():
    assert cita_util(CITA_INICIO)
    assert not cita_util(CITA_CORTA)
    assert not cita_util("supercalifragilisticoespialidoso " * 5)


def test_filtro_de_longitud_descarta_citas_cortas_en_libro(proyecto: Path):
    _escribir_doc(proyecto / "00_inbox", "Libro", f"{CITA_CORTA} {CITA_INICIO}")
    llm = FakeLibro([json.dumps([CITA_CORTA, CITA_INICIO])])

    citas = extraer_citas_libro(proyecto, "libro", llm)

    assert [cita.texto for cita in citas] == [CITA_INICIO]


def test_filtro_de_longitud_descarta_citas_cortas_en_tema(proyecto: Path):
    _escribir_doc(
        proyecto / "00_inbox",
        "Alfa",
        f"{CITA_LIBERTAD} {CITA_CORTA} Otra frase.",
        doc_id="doc-a",
    )
    respuesta = json.dumps(
        [
            {"texto": CITA_CORTA, "documento_id": "doc-a"},
            {"texto": CITA_LIBERTAD, "documento_id": "doc-a"},
        ]
    )
    llm = FakeTema(respuesta)

    citas = extraer_citas_tema(proyecto, "libertad", llm)

    assert [cita.texto for cita in citas] == [CITA_LIBERTAD]


# --- parser robusto ---------------------------------------------------------


def test_parser_acepta_json_puro():
    assert _extraer_items(json.dumps([CITA_INICIO])) == [CITA_INICIO]


def test_parser_acepta_json_en_code_block():
    respuesta = "```json\n" + json.dumps([CITA_INICIO]) + "\n```"
    assert _extraer_items(respuesta) == [CITA_INICIO]


def test_parser_descarta_texto_explicativo_alrededor():
    respuesta = (
        "Aquí tienes las citas más importantes:\n"
        + json.dumps([CITA_INICIO])
        + "\nEspero que te resulten útiles."
    )
    assert _extraer_items(respuesta) == [CITA_INICIO]


def test_parser_desenvuelve_objeto_con_array():
    respuesta = json.dumps({"citas": [CITA_INICIO]})
    assert _extraer_items(respuesta) == [CITA_INICIO]


def test_parser_acepta_objeto_unico():
    item = {"texto": CITA_INICIO, "documento_id": "doc-a"}
    assert _extraer_items(json.dumps(item)) == [item]


def test_parser_envuelve_objeto_unico_sin_texto():
    assert _extraer_items(json.dumps({"a": 1})) == [{"a": 1}]


def test_parser_extrae_cadenas_sin_corchetes():
    respuesta = f'"{CITA_INICIO}"\n"{CITA_FINAL}"'
    assert _extraer_items(respuesta) == [CITA_INICIO, CITA_FINAL]


def test_parser_sin_json_falla_con_mensaje_claro():
    with pytest.raises(ValueError, match="array JSON"):
        _extraer_items("no tengo ninguna cita que ofrecerte hoy")


def test_limpieza_quita_puntos_suspensivos_de_los_extremos():
    assert _limpiar_cita("… texto útil …") == "texto útil"
    assert _limpiar_cita("... otro texto ...") == "otro texto"


def test_libro_limpia_citas_copiadas_de_un_snippet_truncado(proyecto: Path):
    cuerpo = (
        "Esto explica el desarrollo de la economía con dos importantes "
        "secuencias argumentales En primer lugar fundó la teoría del valor "
        "subjetivo como base de su análisis"
    )
    candidata = (
        "…ollo de la economía con dos importantes secuencias argumentales En "
        "primer lugar fundó la teoría del valor subjetivo como base de su "
        "análisis"
    )
    _escribir_doc(proyecto / "00_inbox", "Libro", cuerpo)
    llm = FakeLibro([json.dumps([candidata])])

    citas = extraer_citas_libro(proyecto, "libro", llm)

    assert [cita.texto for cita in citas] == [candidata.lstrip("…")]


# --- renderizado ------------------------------------------------------------


def test_renderizar_citas_modo_libro(proyecto: Path):
    cita = Cita(
        texto="La acción humana es el punto de partida.",
        documento_id="la-accion-humana",
        documento_titulo="La Acción Humana",
        ruta=proyecto / "00_inbox" / "la-accion-humana.md",
        autor="Ludwig von Mises",
    )
    generado = datetime(2026, 1, 2, 3, 4, 5, tzinfo=timezone.utc)

    markdown = renderizar_citas(
        [cita],
        "acción humana",
        generado,
        "libro",
        documento_origen="La Acción Humana",
        base=proyecto / "_meta" / "citas",
    )

    assert markdown.startswith("---\n")
    assert "tema: acción humana" in markdown
    assert "tipo: citas" in markdown
    assert "2026-01-02T03:04:05Z" in markdown
    assert "documento_origen: La Acción Humana" in markdown
    assert "# Citas: acción humana" in markdown
    assert "> La acción humana es el punto de partida." in markdown
    assert "[La Acción Humana](../../00_inbox/la-accion-humana.md) (la-accion-humana)" in markdown


def test_renderizar_citas_modo_tema_sin_documento_origen(proyecto: Path):
    cita = Cita(
        texto="La libertad importa.",
        documento_id="alfa",
        documento_titulo="Alfa",
        ruta=proyecto / "10_docs" / "alfa.md",
        autor=None,
    )

    markdown = renderizar_citas(
        [cita],
        "libertad",
        datetime(2026, 1, 2, 3, 4, 5, tzinfo=timezone.utc),
        "tema",
        base=proyecto / "_meta" / "citas",
    )

    assert "documento_origen" not in markdown
    assert "[Alfa](../../10_docs/alfa.md) (alfa)" in markdown
