"""Unit tests for the pure entity-profile logic.

Spec: openspec/changes/add-generate-profile/specs/core-generation/spec.md
"""

from datetime import datetime, timezone
from pathlib import Path

import pytest

from core.generation.profile import (
    PLACEHOLDER,
    SIN_OBRAS,
    _limpiar_lista,
    _limpiar_texto,
    buscar_menciones,
    construir_contexto,
    generar_secciones,
    renderizar_markdown,
)
from core.ingestion.assembler import ensamblar_documento
from schemas.documento import DocumentoMetadata


class FakeLLM:
    """Returns one answer per profile section; can fail on a given section."""

    def __init__(self, falla_en: str | None = None):
        self.falla_en = falla_en
        self.prompts: list[str] = []

    def generar(self, prompt: str) -> str:
        self.prompts.append(prompt)
        if self.falla_en and self.falla_en in prompt:
            raise RuntimeError("fallo simulado")
        if "introducción de un perfil" in prompt:
            return "Economista austriaco. Defendió el liberalismo clásico."
        if "ideas clave" in prompt:
            return "- Defensa del libre mercado\n- Crítica al socialismo"
        return "- La acción humana\n- Socialismo"


def _doc(
    directorio: Path,
    nombre: str,
    titulo: str,
    cuerpo: str = "Cuerpo del documento.",
    autor: list[str] | None = None,
    resumen: str = "Resumen del documento.",
):
    metadatos: dict = {
        "titulo": titulo,
        "tags": [],
        "conceptos": [],
        "resumen": resumen,
    }
    if autor is not None:
        metadatos["autor"] = autor
    doc = ensamblar_documento(
        cuerpo,
        metadatos,
        {
            "id": DocumentoMetadata.generar_id(titulo),
            "tipo": "pdf",
            "archivo_original": "origen.pdf",
        },
    )
    directorio.mkdir(parents=True, exist_ok=True)
    ruta = directorio / nombre
    ruta.write_text(doc.to_markdown(cuerpo), encoding="utf-8")
    return doc, ruta


# --- Búsqueda de menciones --------------------------------------------------


def test_menciones_en_metadatos_y_cuerpo_se_agrupan_por_documento(tmp_path):
    a = _doc(tmp_path, "a.md", "Documento A", autor=["Ludwig von Mises"])
    b = _doc(
        tmp_path,
        "b.md",
        "Documento B",
        cuerpo=(
            "Ludwig von Mises escribió mucho. Ludwig von Mises insistió en ello."
        ),
    )

    menciones = buscar_menciones("Ludwig von Mises", [a, b])

    por_titulo = {m.titulo: m for m in menciones}
    assert len(menciones) == 2
    assert por_titulo["Documento A"].conteo == 1  # aparece en `autor`
    assert por_titulo["Documento B"].conteo == 2  # dos veces en el cuerpo
    assert por_titulo["Documento B"].fragmentos


def test_nombre_parcial_no_casa_con_palabra_mas_larga(tmp_path):
    doc = _doc(tmp_path, "a.md", "Documento A", cuerpo="Luisa trabajó aquí.")

    assert buscar_menciones("Luis", [doc]) == []


def test_acentos_y_mayusculas_no_ocultan_mencion(tmp_path):
    a = _doc(
        tmp_path,
        "a.md",
        "Documento A",
        cuerpo="El Calculo Economico es imposible en el socialismo.",
    )
    b = _doc(tmp_path, "b.md", "Documento B", cuerpo="MISES era austriaco.")

    assert len(buscar_menciones("cálculo económico", [a])) == 1
    assert len(buscar_menciones("Mises", [b])) == 1


def test_sin_menciones_devuelve_lista_vacia(tmp_path):
    doc = _doc(tmp_path, "a.md", "Documento A", cuerpo="Texto sin la entidad.")

    assert buscar_menciones("Entidad Inexistente", [doc]) == []


def test_referencias_ordenadas_por_menciones_y_titulo(tmp_path):
    tres = _doc(
        tmp_path, "tres.md", "Tres", cuerpo="Mises. Mises. Mises."
    )
    una = _doc(tmp_path, "una.md", "Una", cuerpo="Solo Mises.")
    dos = _doc(tmp_path, "dos.md", "Dos", cuerpo="Mises y Mises.")

    menciones = buscar_menciones("Mises", [una, dos, tres])

    assert [m.titulo for m in menciones] == ["Tres", "Dos", "Una"]


# --- Contexto y secciones ---------------------------------------------------


def test_una_llamada_al_llm_por_seccion(tmp_path):
    doc = _doc(tmp_path, "a.md", "Documento A", cuerpo="Mises escribió.")
    menciones = buscar_menciones("Mises", [doc])
    llm = FakeLLM()

    generar_secciones("Mises", construir_contexto(menciones), llm)

    assert len(llm.prompts) == 3
    assert "introducción de un perfil" in llm.prompts[0]
    assert "ideas clave" in llm.prompts[1]
    assert "obras" in llm.prompts[2]


def test_fallo_de_una_seccion_usa_placeholder_y_continua(tmp_path):
    llm = FakeLLM(falla_en="ideas clave")

    secciones, fallos = generar_secciones("Mises", "contexto", llm)

    assert len(fallos) == 1
    assert secciones["resumen"]
    assert secciones["ideas"] is None
    assert secciones["obras"]


@pytest.mark.parametrize(
    ("respuesta", "esperado"),
    [
        ("- uno\n- dos", ["uno", "dos"]),
        ("1. uno\n2. dos", ["uno", "dos"]),
        ("```\n- uno\n- dos\n```", ["uno", "dos"]),
        ('["uno", "dos"]', ["uno", "dos"]),
        ('{"ideas": ["uno", "dos"]}', ["uno", "dos"]),
        ('{"obras": []}', []),
        ("", None),
        ("{}", None),
    ],
)
def test_limpiar_lista(respuesta, esperado):
    assert _limpiar_lista(respuesta) == esperado


def test_respuesta_json_del_modelo_se_acepta(tmp_path):
    doc = _doc(tmp_path, "a.md", "Documento A", cuerpo="Mises escribió.")

    class JsonLLM:
        def generar(self, prompt: str) -> str:
            if "introducción de un perfil" in prompt:
                return '{"resumen": "Economista austriaco. Liberal clásico."}'
            if "ideas clave" in prompt:
                return '{"ideas": ["Libre mercado", "Crítica al socialismo"]}'
            return '{"obras": ["La acción humana"]}'

    secciones, fallos = generar_secciones(
        "Mises", "contexto", JsonLLM()
    )

    assert fallos == []
    assert secciones["resumen"] == "Economista austriaco. Liberal clásico."
    assert secciones["ideas"] == ["Libre mercado", "Crítica al socialismo"]
    assert secciones["obras"] == ["La acción humana"]


def test_obras_vacias_no_cuentan_como_fallo():
    class SinObrasLLM:
        def generar(self, prompt: str) -> str:
            if "introducción de un perfil" in prompt:
                return '{"resumen": "Un concepto."}'
            if "ideas clave" in prompt:
                return '{"ideas": ["Una idea"]}'
            return '{"obras": []}'

    secciones, fallos = generar_secciones("Concepto", "contexto", SinObrasLLM())

    assert fallos == []
    assert secciones["obras"] == SIN_OBRAS


@pytest.mark.parametrize(
    ("respuesta", "esperado"),
    [
        ('{"resumen": "Dos frases. Claras."}', "Dos frases. Claras."),
        ("#", ""),
        ("## Introducción", ""),
        ("---", ""),
        ("Texto normal. Otra frase.", "Texto normal. Otra frase."),
    ],
)
def test_limpiar_texto(respuesta, esperado):
    assert _limpiar_texto(respuesta) == esperado


# --- Renderizado ------------------------------------------------------------


def _perfil_renderizado(tmp_path, entidad="Ludwig von Mises"):
    inbox = tmp_path / "00_inbox"
    docs = tmp_path / "10_docs"
    a = _doc(inbox, "a.md", "La Acción Humana", cuerpo=f"{entidad} y su obra.")
    b = _doc(docs, "b.md", "Socialismo", cuerpo=f"{entidad} criticó el socialismo.")
    menciones = buscar_menciones(entidad, [a, b])
    secciones, fallos = generar_secciones(
        entidad, construir_contexto(menciones), FakeLLM()
    )
    base = tmp_path / "_meta" / "perfiles"
    markdown = renderizar_markdown(
        entidad,
        secciones,
        menciones,
        datetime(2026, 12, 6, 10, 30, tzinfo=timezone.utc),
        base=base,
    )
    return markdown


def test_render_incluye_las_cuatro_secciones_en_orden(tmp_path):
    markdown = _perfil_renderizado(tmp_path)

    assert markdown.startswith("# Perfil: Ludwig von Mises")
    assert "Generado automáticamente el 2026-12-06T10:30:00Z" in markdown
    posiciones = [
        markdown.index("## Resumen"),
        markdown.index("## Ideas clave / Contribuciones"),
        markdown.index("## Obras mencionadas"),
        markdown.index("## Referencias"),
    ]
    assert posiciones == sorted(posiciones)
    assert "- Defensa del libre mercado" in markdown
    assert "- La acción humana" in markdown


def test_enlaces_relativos_desde_meta_perfiles(tmp_path):
    markdown = _perfil_renderizado(tmp_path)

    assert "(../../00_inbox/a.md)" in markdown
    assert "(../../10_docs/b.md)" in markdown


def test_render_muestra_placeholder_si_falla_una_seccion(tmp_path):
    doc = _doc(tmp_path / "00_inbox", "a.md", "Documento A", cuerpo="Mises escribió.")
    menciones = buscar_menciones("Mises", [doc])
    secciones, _ = generar_secciones(
        "Mises", construir_contexto(menciones), FakeLLM(falla_en="ideas clave")
    )

    markdown = renderizar_markdown(
        "Mises",
        secciones,
        menciones,
        datetime(2026, 12, 6, tzinfo=timezone.utc),
        base=tmp_path / "_meta" / "perfiles",
    )

    assert PLACEHOLDER in markdown
