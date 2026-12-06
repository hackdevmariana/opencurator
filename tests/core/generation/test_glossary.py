"""Unit tests for the pure glossary logic.

Spec: openspec/changes/add-generate-glossary/specs/core-generation/spec.md
"""

from datetime import datetime, timezone
from pathlib import Path

import pytest

from core.generation.glossary import (
    MARCADOR_UNO,
    PLACEHOLDER,
    _limpiar_definicion,
    agrupar_conceptos,
    construir_contexto,
    generar_definiciones,
    renderizar_markdown,
)
from core.ingestion.assembler import ensamblar_documento


class FakeLLM:
    """One definition per prompt; can fail for prompts containing a term."""

    def __init__(self, falla_en: str | None = None):
        self.falla_en = falla_en
        self.prompts: list[str] = []

    def generar(self, prompt: str) -> str:
        self.prompts.append(prompt)
        if self.falla_en and f'Término: "{self.falla_en}"' in prompt:
            raise RuntimeError("fallo simulado")
        return "Definición de prueba en dos frases. Segunda frase."


def _doc(
    tmp_path: Path,
    nombre: str,
    titulo: str,
    conceptos: list[str],
    resumen: str = "Resumen del documento.",
    cuerpo: str = "Cuerpo del documento.",
):
    doc = ensamblar_documento(
        cuerpo,
        {"titulo": titulo, "tags": [], "conceptos": conceptos, "resumen": resumen},
        {"id": doc_id(titulo), "tipo": "pdf", "archivo_original": "origen.pdf"},
    )
    ruta = tmp_path / nombre
    ruta.write_text(doc.to_markdown(cuerpo), encoding="utf-8")
    return doc, ruta


def doc_id(titulo: str) -> str:
    from schemas.documento import DocumentoMetadata

    return DocumentoMetadata.generar_id(titulo)


def _tres_documentos(tmp_path: Path):
    a = _doc(tmp_path, "a.md", "Documento A", ["socialismo", "calculo-economico"])
    b = _doc(tmp_path, "b.md", "Documento B", ["socialismo", "propiedad-privada"])
    c = _doc(
        tmp_path,
        "c.md",
        "Documento C",
        ["socialismo", "libre-mercado", "orden-espontaneo"],
    )
    return [a, b, c]


# --- Agrupación -------------------------------------------------------------


def test_tres_documentos_producen_cinco_terminos(tmp_path):
    entradas = agrupar_conceptos(_tres_documentos(tmp_path))

    assert len(entradas) == 5
    assert {e.clave for e in entradas} == {
        "socialismo",
        "calculo-economico",
        "propiedad-privada",
        "libre-mercado",
        "orden-espontaneo",
    }


def test_orden_alfabetico_por_slug(tmp_path):
    entradas = agrupar_conceptos(_tres_documentos(tmp_path))

    claves = [e.clave for e in entradas]
    assert claves == sorted(claves)
    assert claves[0] == "calculo-economico"


def test_variantes_se_agrupan_bajo_la_forma_mas_frecuente(tmp_path):
    documentos = [
        _doc(tmp_path, "a.md", "Doc A", ["Socialismo"]),
        _doc(tmp_path, "b.md", "Doc B", ["socialismo"]),
        _doc(tmp_path, "c.md", "Doc C", ["socialismo"]),
    ]

    entradas = agrupar_conceptos(documentos)

    assert len(entradas) == 1
    entrada = entradas[0]
    assert entrada.clave == "socialismo"
    assert entrada.termino == "socialismo"
    assert entrada.variantes == ["Socialismo"]
    assert len(entrada.referencias) == 3


def test_forma_mas_frecuente_conserva_tildes(tmp_path):
    documentos = [
        _doc(tmp_path, "a.md", "Doc A", ["cálculo económico"]),
        _doc(tmp_path, "b.md", "Doc B", ["Cálculo económico"]),
        _doc(tmp_path, "c.md", "Doc C", ["cálculo económico"]),
    ]

    entradas = agrupar_conceptos(documentos)

    assert len(entradas) == 1
    assert entradas[0].clave == "calculo-economico"
    assert entradas[0].termino == "cálculo económico"
    assert entradas[0].variantes == ["Cálculo económico"]


def test_empate_prefiere_mayuscula_inicial(tmp_path):
    documentos = [
        _doc(tmp_path, "a.md", "Doc A", ["Socialismo"]),
        _doc(tmp_path, "b.md", "Doc B", ["socialismo"]),
    ]

    entradas = agrupar_conceptos(documentos)

    assert entradas[0].termino == "Socialismo"
    assert entradas[0].variantes == ["socialismo"]


def test_misma_ruta_no_duplica_referencias(tmp_path):
    doc, ruta = _doc(tmp_path, "a.md", "Doc A", ["socialismo", "Socialismo"])

    entradas = agrupar_conceptos([(doc, ruta)])

    assert len(entradas) == 1
    assert len(entradas[0].referencias) == 1


# --- Definiciones -----------------------------------------------------------


def test_una_llamada_al_llm_por_termino(tmp_path):
    entradas = agrupar_conceptos(_tres_documentos(tmp_path))
    llm = FakeLLM()

    generar_definiciones(entradas, llm)

    assert len(llm.prompts) == len(entradas) == 5
    for entrada in entradas:
        assert entrada.definicion == "Definición de prueba en dos frases. Segunda frase."


def test_fallo_de_un_termino_usa_placeholder_y_continua(tmp_path):
    entradas = agrupar_conceptos(_tres_documentos(tmp_path))
    llm = FakeLLM(falla_en="socialismo")

    fallos = generar_definiciones(entradas, llm)

    assert len(fallos) == 1
    por_clave = {e.clave: e for e in entradas}
    assert por_clave["socialismo"].definicion == PLACEHOLDER
    for clave in ("calculo-economico", "propiedad-privada"):
        assert por_clave[clave].definicion != PLACEHOLDER


@pytest.mark.parametrize(
    ("respuesta", "esperado"),
    [
        (
            '{"socialismo": "Sistema económico colectivista."}',
            "Sistema económico colectivista.",
        ),
        ("```\nDefinición con fence.\n```", "Definición con fence."),
        ('"Entre comillas."', "Entre comillas."),
        ("{}", ""),
        ("{ }", ""),
    ],
)
def test_limpiar_definicion(respuesta, esperado):
    assert _limpiar_definicion(respuesta) == esperado


def test_definicion_envolvuelta_en_json_se_limpia(tmp_path):
    doc, ruta = _doc(tmp_path, "a.md", "Doc A", ["socialismo"])

    class JsonLLM:
        def generar(self, prompt: str) -> str:
            return '{"socialismo": "Sistema económico colectivista."}'

    entradas = agrupar_conceptos([(doc, ruta)])
    fallos = generar_definiciones(entradas, JsonLLM())

    assert fallos == []
    assert entradas[0].definicion == "Sistema económico colectivista."


def test_respuesta_json_vacia_usa_placeholder(tmp_path):
    doc, ruta = _doc(tmp_path, "a.md", "Doc A", ["socialismo"])

    class VacioLLM:
        def generar(self, prompt: str) -> str:
            return "{ }"

    entradas = agrupar_conceptos([(doc, ruta)])
    fallos = generar_definiciones(entradas, VacioLLM())

    assert len(fallos) == 1
    assert entradas[0].definicion == PLACEHOLDER


def test_contexto_incluye_frases_del_cuerpo_con_tildes(tmp_path):
    doc, ruta = _doc(
        tmp_path,
        "a.md",
        "Doc A",
        ["calculo-economico"],
        cuerpo="El cálculo económico es central para el socialismo. Otra idea suelta.",
    )
    entradas = agrupar_conceptos([(doc, ruta)])

    contexto = construir_contexto(entradas[0])

    assert "El cálculo económico es central" in contexto
    assert "Otra idea suelta" not in contexto


# --- Renderizado ------------------------------------------------------------


def test_enlaces_relativos_desde_meta(tmp_path):
    inbox = tmp_path / "00_inbox"
    docs = tmp_path / "10_docs"
    inbox.mkdir()
    docs.mkdir()
    a = _doc(inbox, "el-socialismo.md", "El Socialismo", ["socialismo"])
    b = _doc(docs, "socialismo-calculo.md", "Socialismo, cálculo económico", ["socialismo"])
    entradas = agrupar_conceptos([a, b])
    generar_definiciones(entradas, FakeLLM())

    markdown = renderizar_markdown(
        entradas, datetime.now(timezone.utc), base=tmp_path / "_meta"
    )

    assert "(../00_inbox/el-socialismo.md)" in markdown
    assert "(../10_docs/socialismo-calculo.md)" in markdown


def test_marcador_solo_para_terminos_de_un_documento(tmp_path):
    documentos = [
        _doc(tmp_path, "a.md", "Doc A", ["socialismo", "anarcocapitalismo"]),
        _doc(tmp_path, "b.md", "Doc B", ["socialismo"]),
    ]
    entradas = agrupar_conceptos(documentos)
    generar_definiciones(entradas, FakeLLM())

    markdown = renderizar_markdown(entradas, datetime.now(timezone.utc))

    secciones = markdown.split("### ")
    unico = next(s for s in secciones if s.startswith("anarcocapitalismo"))
    compartido = next(s for s in secciones if s.startswith("socialismo"))
    assert MARCADOR_UNO in unico
    assert MARCADOR_UNO not in compartido


def test_formato_cabecera_y_timestamp(tmp_path):
    entradas = agrupar_conceptos(_tres_documentos(tmp_path))
    generar_definiciones(entradas, FakeLLM())

    markdown = renderizar_markdown(
        entradas, datetime(2026, 12, 5, 22, 45, 0, tzinfo=timezone.utc)
    )

    assert markdown.startswith("# Glosario\n")
    assert "Generado automáticamente el 2026-12-05T22:45:00Z" in markdown
    assert "## Términos" in markdown
    assert "**Referencias:**" in markdown
    assert markdown.endswith("\n")
