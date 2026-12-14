"""Unit tests for the pure entity-profile logic.

Spec: openspec/changes/improve-profile-quality/specs/core-generation/spec.md
"""

from datetime import datetime, timezone
from pathlib import Path

import json

import pytest
import yaml

from core.generation.glossary import MARCADOR_TRUNCADO
from core.generation.profile import (
    MIN_OBRAS_DEDUP,
    PLACEHOLDER,
    SIN_OBRAS,
    TITULOS_GENERICOS,
    _es_titulo_valido,
    _limpiar_lista,
    _limpiar_texto,
    buscar_menciones,
    combinar_obras,
    construir_contexto,
    deduplicar_obras,
    extraer_obras_de_metadatos,
    generar_secciones,
    generar_variantes_automaticas,
    mergear_variantes,
    prompt_deduplicar_obras,
    prompt_resumen,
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
        if "perfil rápido" in prompt:
            return (
                '{"resumen": "Economista austriaco. Liberal clásico.", '
                '"ideas": ["Libre mercado", "Crítica al socialismo"], '
                '"obras": ["La acción humana"]}'
            )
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
    assert secciones["obras"] == [{"titulo": "La acción humana", "origen": "ia"}]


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

    assert markdown.startswith("---\n")
    assert "# Perfil: Ludwig von Mises" in markdown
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


# --- Calidad del perfil -----------------------------------------------------


def test_contexto_largo_se_trunca_en_cada_llamada():
    llm = FakeLLM()

    generar_secciones("Mises", "a" * 5000, llm)

    assert len(llm.prompts) == 3
    for prompt in llm.prompts:
        assert MARCADOR_TRUNCADO in prompt
        assert "a" * 3001 not in prompt
        assert "ÚNICAMENTE en español" in prompt


def test_seccion_con_cjk_usa_placeholder_y_continua():
    class CjkLLM:
        def generar(self, prompt: str) -> str:
            if "introducción de un perfil" in prompt:
                return "市场竞争对于企业具有重要影响。"
            if "ideas clave" in prompt:
                return "- Libre mercado"
            return "- La acción humana"

    secciones, fallos = generar_secciones("Mises", "contexto", CjkLLM())

    assert secciones["resumen"] is None
    assert len(fallos) == 1
    assert secciones["ideas"] == ["Libre mercado"]
    assert secciones["obras"] == [{"titulo": "La acción humana", "origen": "ia"}]


def test_modo_rapido_usa_una_sola_llamada():
    llm = FakeLLM()

    secciones, fallos = generar_secciones("Mises", "contexto", llm, rapido=True)

    assert len(llm.prompts) == 1
    assert fallos == []
    assert secciones["resumen"] == "Economista austriaco. Liberal clásico."
    assert secciones["ideas"] == ["Libre mercado", "Crítica al socialismo"]
    assert secciones["obras"] == [{"titulo": "La acción humana", "origen": "ia"}]


def test_frontmatter_yaml_marca_las_obras_como_ia(tmp_path):
    markdown = _perfil_renderizado(tmp_path)

    _, frontmatter, cuerpo = markdown.split("---", 2)
    datos = yaml.safe_load(frontmatter)
    assert datos["entidad"] == "Ludwig von Mises"
    assert datos["generado"] == "2026-12-06T10:30:00Z"
    assert datos["obras"] == [
        {"titulo": "La acción humana", "origen": "ia"},
        {"titulo": "Socialismo", "origen": "ia"},
    ]
    assert cuerpo.lstrip().startswith("# Perfil: Ludwig von Mises")


# --- Obras deterministas ----------------------------------------------------


def test_extraer_obras_de_metadatos_cuando_entidad_es_autora(tmp_path):
    doc, _ = _doc(
        tmp_path, "a.md", "La Acción Humana", autor=["Murray N. Rothbard"]
    )
    otro, _ = _doc(tmp_path, "b.md", "Otro libro", autor=["Friedrich A. Hayek"])

    obras = extraer_obras_de_metadatos("Murray N. Rothbard", [doc, otro])

    assert obras == ["La Acción Humana"]


def test_extraer_obras_de_metadatos_desde_fuentes_citadas(tmp_path):
    doc = ensamblar_documento(
        "Cuerpo.",
        {
            "titulo": "Ensayo sobre Rothbard",
            "tags": [],
            "conceptos": [],
            "resumen": "Resumen.",
        },
        {
            "id": DocumentoMetadata.generar_id("Ensayo sobre Rothbard"),
            "tipo": "pdf",
            "archivo_original": "origen.pdf",
            "titulo": "El hombre, la economía y el estado",
            "autor": ["Murray N. Rothbard"],
        },
    )

    obras = extraer_obras_de_metadatos("Murray N. Rothbard", [doc])

    assert obras == ["El hombre, la economía y el estado"]


def test_titulos_genericos_no_son_obras(tmp_path):
    generico, _ = _doc(
        tmp_path, "a.md", "Título del documento", autor=["Murray N. Rothbard"]
    )

    assert extraer_obras_de_metadatos("Murray N. Rothbard", [generico]) == []
    assert not _es_titulo_valido("Título del documento")
    assert not _es_titulo_valido(None)
    assert not _es_titulo_valido("abc")
    assert "título del documento" in TITULOS_GENERICOS


def test_combinar_obras_sin_duplicados_con_origenes():
    combinadas = combinar_obras(
        ["La Acción Humana"], ["la accion humana", "Socialismo"]
    )

    assert combinadas == [
        {"titulo": "La Acción Humana", "origen": "metadatos"},
        {"titulo": "Socialismo", "origen": "ia"},
    ]


def test_prompt_de_resumen_pide_exhaustividad():
    prompt = prompt_resumen("Murray N. Rothbard", "contexto")

    assert "Mínimo 4-5 frases" in prompt
    assert "años de vida" in prompt
    assert "ÚNICAMENTE en español" in prompt


def test_frontmatter_marca_obras_de_metadatos_y_de_ia(tmp_path):
    _doc(tmp_path, "a.md", "Doc A", cuerpo="Cuerpo del documento.")
    secciones, _ = generar_secciones(
        "Mises", "contexto", FakeLLM(), obras_metadatos=["La Acción Humana"]
    )

    markdown = renderizar_markdown(
        "Mises",
        secciones,
        [],
        datetime(2026, 12, 6, tzinfo=timezone.utc),
        base=tmp_path / "_meta" / "perfiles",
    )

    _, frontmatter, _ = markdown.split("---", 2)
    datos = yaml.safe_load(frontmatter)
    assert datos["obras"] == [
        {"titulo": "La Acción Humana", "origen": "metadatos"},
        {"titulo": "Socialismo", "origen": "ia"},
    ]


# --- Normalización de autores y matching tolerante --------------------------



def test_extraer_obras_encuentra_autor_con_iniciales_o_sin_ellas(tmp_path):
    completo, _ = _doc(
        tmp_path, "a.md", "La Acción Humana", autor=["Murray N. Rothbard"]
    )
    sin_inicial, _ = _doc(
        tmp_path, "b.md", "El hombre y el Estado", autor=["Murray Rothbard"]
    )

    assert extraer_obras_de_metadatos("Murray Rothbard", [completo]) == [
        "La Acción Humana"
    ]
    assert extraer_obras_de_metadatos("Murray N. Rothbard", [sin_inicial]) == [
        "El hombre y el Estado"
    ]


def test_extraer_obras_encuentra_autor_con_particulas_y_apellido(tmp_path):
    doc, _ = _doc(tmp_path, "a.md", "La Acción Humana", autor=["Ludwig von Mises"])

    assert extraer_obras_de_metadatos("Ludwig Mises", [doc]) == ["La Acción Humana"]
    assert extraer_obras_de_metadatos("Ludwig von Mises", [doc]) == [
        "La Acción Humana"
    ]
    assert extraer_obras_de_metadatos("Mises", [doc]) == ["La Acción Humana"]


def test_extraer_obras_ignora_autores_distintos(tmp_path):
    doc, _ = _doc(tmp_path, "a.md", "La Acción Humana", autor=["Friedrich A. Hayek"])

    assert extraer_obras_de_metadatos("Murray Rothbard", [doc]) == []


def test_menciones_encuentran_iniciales_y_particulas(tmp_path):
    con_inicial = _doc(
        tmp_path, "a.md", "Documento A", autor=["Murray N. Rothbard"]
    )
    con_particula = _doc(
        tmp_path,
        "b.md",
        "Documento B",
        cuerpo="Ludwig von Mises escribió esto.",
    )

    por_titulo = {m.titulo: m for m in buscar_menciones("Murray Rothbard", [con_inicial])}
    assert por_titulo["Documento A"].conteo == 1
    assert len(buscar_menciones("Ludwig Mises", [con_particula])) == 1


def test_menciones_toleran_guiones_equivalentes_a_espacios(tmp_path):
    doc = _doc(
        tmp_path, "a.md", "Documento A", cuerpo="Hans-Hermann Hoppe expuso su tesis."
    )

    assert len(buscar_menciones("Hans Hermann Hoppe", [doc])) == 1


# --- Deduplicación de obras por traducción ---------------------------------


class FakeDedupLLM:
    """Answers the deduplication prompt; counts calls."""

    def __init__(self, respuesta: str = '{"duplicados": []}'):
        self.respuesta = respuesta
        self.llamadas = 0

    def generar(self, prompt: str) -> str:
        self.llamadas += 1
        return self.respuesta


def _cinco_obras():
    return [
        {"titulo": "El hombre, la economía y el estado", "origen": "metadatos"},
        {"titulo": "LA ÉTICA DE LA LIBERTAD", "origen": "metadatos"},
        {"titulo": "The Ethics of Liberty", "origen": "ia"},
        {"titulo": "La Gran Depresión", "origen": "metadatos"},
        {"titulo": "Teoría general del capital", "origen": "metadatos"},
    ]


def test_prompt_deduplicar_obras_lista_titulos_y_pide_json():
    prompt = prompt_deduplicar_obras(_cinco_obras())

    assert "1. El hombre, la economía y el estado" in prompt
    assert '{"duplicados": [["título1", "título2"], ...]}' in prompt
    assert "Responde ÚNICAMENTE en español" in prompt


def test_deduplicar_obras_colapsa_traducciones_conservando_orden():
    llm = FakeDedupLLM(
        '{"duplicados": [["LA ÉTICA DE LA LIBERTAD", "The Ethics of Liberty"]]}'
    )

    resultado = deduplicar_obras(_cinco_obras(), llm)

    assert [obra["titulo"] for obra in resultado] == [
        "El hombre, la economía y el estado",
        "LA ÉTICA DE LA LIBERTAD",
        "La Gran Depresión",
        "Teoría general del capital",
    ]


def test_deduplicar_obras_con_menos_de_cinco_no_llama_al_llm():
    obras = _cinco_obras()[: MIN_OBRAS_DEDUP - 1]
    llm = FakeDedupLLM()

    resultado = deduplicar_obras(obras, llm)

    assert resultado == obras
    assert llm.llamadas == 0


def test_deduplicar_obras_prefiere_metadatos_sobre_ia():
    obras = [
        {"titulo": "The Ethics of Liberty", "origen": "ia"},
        {"titulo": "LA ÉTICA DE LA LIBERTAD", "origen": "metadatos"},
        {"titulo": "La Gran Depresión", "origen": "metadatos"},
        {"titulo": "Teoría general del capital", "origen": "metadatos"},
        {"titulo": "El hombre, la economía y el estado", "origen": "metadatos"},
    ]
    llm = FakeDedupLLM(
        '{"duplicados": [["The Ethics of Liberty", "LA ÉTICA DE LA LIBERTAD"]]}'
    )

    resultado = deduplicar_obras(obras, llm)

    assert {obra["titulo"] for obra in resultado} == {
        "LA ÉTICA DE LA LIBERTAD",
        "La Gran Depresión",
        "Teoría general del capital",
        "El hombre, la economía y el estado",
    }
    assert next(
        obra for obra in resultado if "ÉTICA" in obra["titulo"]
    )["origen"] == "metadatos"


def test_deduplicar_obras_encadena_pares_transitivos():
    llm = FakeDedupLLM(
        '{"duplicados": [["Terapia", "Therapy"], ["Therapy", "Thérapie"]]}'
    )
    obras = [
        {"titulo": "Terapia", "origen": "metadatos"},
        {"titulo": "Therapy", "origen": "ia"},
        {"titulo": "Thérapie", "origen": "ia"},
        {"titulo": "La Gran Depresión", "origen": "metadatos"},
        {"titulo": "Teoría general del capital", "origen": "metadatos"},
    ]

    resultado = deduplicar_obras(obras, llm)

    assert [obra["titulo"] for obra in resultado] == [
        "Terapia",
        "La Gran Depresión",
        "Teoría general del capital",
    ]


def test_deduplicar_obras_fallo_del_llm_mantiene_lista_y_avisa():
    obras = _cinco_obras()
    avisos: list[str] = []

    resultado = deduplicar_obras(
        obras, FakeDedupLLM("esto no es JSON"), on_aviso=avisos.append
    )

    assert resultado == obras
    assert avisos == ["No se pudieron deduplicar las obras automáticamente."]


def test_generar_secciones_deduplica_tras_combinar_obras():
    class FakeLLMConDedup(FakeLLM):
        def generar(self, prompt: str) -> str:
            if "traducciones del mismo libro" in prompt:
                self.prompts.append(prompt)
                return '{"duplicados": [["La acción humana", "Human Action"]]}'
            return super().generar(prompt)

    llm = FakeLLMConDedup()
    secciones, fallos = generar_secciones(
        "Mises",
        "contexto",
        llm,
        obras_metadatos=[
            "Human Action",
            "La Gran Depresión",
            "Teoría general del capital",
            "El hombre, la economía y el estado",
        ],
    )

    titulos = [obra["titulo"] for obra in secciones["obras"]]
    assert titulos == [
        "Human Action",
        "La Gran Depresión",
        "Teoría general del capital",
        "El hombre, la economía y el estado",
        "Socialismo",
    ]
    assert "La acción humana" not in titulos
    assert fallos == []
    assert len(llm.prompts) == 4  # tres secciones + deduplicación


# --- Filtrado de obras del LLM ---------------------------------------------


class FakeLLMConObras(FakeLLM):
    """FakeLLM whose obras call returns the given titles as JSON."""

    def __init__(self, obras: list[str]):
        super().__init__()
        self._obras = obras

    def generar(self, prompt: str) -> str:
        if "Lista TODAS las obras" in prompt:
            self.prompts.append(prompt)
            return json.dumps({"obras": self._obras})
        return super().generar(prompt)


def test_fix1_obra_llm_con_titulo_generico_no_aparece(tmp_path):
    doc, _ = _doc(
        tmp_path, "generico.md", "Título del documento", autor=["Ludwig von Mises"]
    )
    llm = FakeLLMConObras(["Título del documento"])

    secciones, fallos = generar_secciones(
        "Mises", "contexto", llm, obras_metadatos=[], documentos=[doc]
    )

    assert "Título del documento" not in str(secciones["obras"])
    assert secciones["obras"] == SIN_OBRAS
    assert fallos == []


def test_fix2_obra_llm_de_otro_autor_se_descarta(tmp_path):
    hoppe, _ = _doc(
        tmp_path,
        "hoppe.md",
        "Monarquía, Democracia y Orden natural",
        autor=["Hans-Hermann Hoppe"],
    )
    mises, _ = _doc(
        tmp_path, "mises.md", "La Acción Humana", autor=["Ludwig von Mises"]
    )
    llm = FakeLLMConObras(
        ["Monarquía, Democracia y Orden natural", "La Acción Humana"]
    )

    secciones, fallos = generar_secciones(
        "Mises", "contexto", llm, obras_metadatos=[], documentos=[hoppe, mises]
    )

    assert [obra["titulo"] for obra in secciones["obras"]] == ["La Acción Humana"]
    assert fallos == []


def test_obra_llm_ausente_de_metadatos_se_conserva(tmp_path):
    doc, _ = _doc(
        tmp_path, "otro.md", "Documento cualquiera", autor=["Ludwig von Mises"]
    )
    llm = FakeLLMConObras(["Obra Inexistente en Metadatos"])

    secciones, fallos = generar_secciones(
        "Mises", "contexto", llm, obras_metadatos=[], documentos=[doc]
    )

    assert [obra["titulo"] for obra in secciones["obras"]] == [
        "Obra Inexistente en Metadatos"
    ]
    assert fallos == []


def test_obra_llm_de_documento_sin_autor_se_conserva(tmp_path):
    doc, _ = _doc(tmp_path, "sin-autor.md", "La Acción Humana")
    llm = FakeLLMConObras(["La Acción Humana"])

    secciones, fallos = generar_secciones(
        "Mises", "contexto", llm, obras_metadatos=[], documentos=[doc]
    )

    assert [obra["titulo"] for obra in secciones["obras"]] == ["La Acción Humana"]
    assert fallos == []


# --- variantes (normalización de autores) -----------------------------------


def test_regenerar_conserva_variantes_previas(tmp_path):
    entidad = "Ludwig von Mises"
    base = tmp_path / "_meta" / "perfiles"
    base.mkdir(parents=True)
    previo = base / f"{DocumentoMetadata.generar_id(entidad)}.md"
    previo.write_text(
        "---\n"
        "entidad: Ludwig von Mises\n"
        "generado: 2026-01-01T00:00:00Z\n"
        "obras: []\n"
        "variantes:\n"
        "- L. von Mises\n"
        "- Mises\n"
        "---\n\n"
        "# Perfil: Ludwig von Mises\n",
        encoding="utf-8",
    )

    markdown = _perfil_renderizado(tmp_path)
    frontmatter = yaml.safe_load(markdown.split("---", 2)[1])

    assert frontmatter["variantes"] == ["L. von Mises", "Mises"]


def test_perfil_nuevo_no_inventa_variantes(tmp_path):
    markdown = _perfil_renderizado(tmp_path)
    frontmatter = yaml.safe_load(markdown.split("---", 2)[1])

    assert "variantes" not in frontmatter


# --- variantes: generación automática y merge --------------------------------


def test_variantes_automaticas_cubren_las_mutaciones_comunes():
    variantes = generar_variantes_automaticas("Joseph Alois Schumpeter")

    assert variantes == [
        "Joseph A. Schumpeter",
        "joseph a. schumpeter",
        "Joseph Alois Schumpeter",
        "joseph alois schumpeter",
        "JOSEPH ALOIS SCHUMPETER",
        "Joseph Schumpeter",
        "Schumpeter",
    ]


def test_variantes_automaticas_quitan_particulas():
    variantes = generar_variantes_automaticas("Ludwig von Mises")

    assert "Ludwig Mises" in variantes


def test_variantes_automaticas_con_un_solo_token():
    variantes = generar_variantes_automaticas("Platón")

    assert set(variantes) == {"Platón", "platón", "PLATÓN"}
    assert len(variantes) == len(set(variantes))


def test_variantes_automaticas_con_dos_tokens():
    variantes = generar_variantes_automaticas("Platón Sócrates")

    assert "Platón S." in variantes
    assert "Sócrates" in variantes
    assert "Platón" not in variantes


def test_variantes_automaticas_no_generan_honorificos_sueltos():
    variantes = generar_variantes_automaticas("Roy A. Childs, Jr.")

    assert "Childs, Jr." in variantes
    assert "Roy Childs" in variantes
    assert "Jr." not in variantes


def test_variantes_automaticas_detectan_honorifico_sin_punto():
    variantes = generar_variantes_automaticas("Roy A. Childs Jr")

    assert "Jr" not in variantes
    assert "Childs Jr" in variantes


def test_variantes_automaticas_conservan_apellidos_no_bloqueados():
    variantes = generar_variantes_automaticas("David S. D'Amato")

    assert "D'Amato" in variantes


def test_mergear_variantes_quita_duplicados_case_insensitive():
    assert mergear_variantes(
        ["Schumpeter"], ["schumpeter", "Prof. Schumpeter"]
    ) == ["Schumpeter", "Prof. Schumpeter"]


def test_mergear_variantes_vacio():
    assert mergear_variantes([], []) == []
    assert mergear_variantes(["Mises"], []) == ["Mises"]


def test_mergear_variantes_hace_strip_y_descarta_vacios():
    assert mergear_variantes([], [" b ", "", "a"]) == ["b", "a"]


def test_render_fusiona_variantes_nuevas_con_existentes(tmp_path):
    entidad = "Ludwig von Mises"
    base = tmp_path / "_meta" / "perfiles"
    base.mkdir(parents=True)
    (base / f"{DocumentoMetadata.generar_id(entidad)}.md").write_text(
        "---\nentidad: Ludwig von Mises\nvariantes:\n- Schumpeter\n---\n",
        encoding="utf-8",
    )
    doc = _doc(
        tmp_path / "00_inbox",
        "a.md",
        "La Acción Humana",
        cuerpo="Mises escribió.",
    )
    menciones = buscar_menciones(entidad, [doc])
    secciones, _ = generar_secciones(
        entidad, construir_contexto(menciones), FakeLLM()
    )

    markdown = renderizar_markdown(
        entidad,
        secciones,
        menciones,
        datetime(2026, 12, 6, 10, 30, tzinfo=timezone.utc),
        base=base,
        variantes_nuevas=["Prof. Schumpeter", "schumpeter"],
    )
    frontmatter = yaml.safe_load(markdown.split("---", 2)[1])

    assert frontmatter["variantes"] == ["Schumpeter", "Prof. Schumpeter"]
