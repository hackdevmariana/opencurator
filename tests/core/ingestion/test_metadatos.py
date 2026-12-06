"""Tests for extraer_metadatos.

Spec: openspec/changes/add-ingestion-core/specs/core-ingestion/spec.md
"""

import json
import re

import pytest

from core.ingestion.metadata import extraer_metadatos

VALIDO = {
    "titulo": "La Escuela de Salamanca",
    "tags": ["historia", "filosofia"],
    "resumen": "Análisis del pensamiento de la Escuela de Salamanca.",
    "conceptos": ["derecho-natural", "escolastica"],
}


class FakeLLM:
    def __init__(self, respuesta: str):
        self.respuesta = respuesta
        self.prompts: list[str] = []

    def generar(self, prompt: str) -> str:
        self.prompts.append(prompt)
        return self.respuesta


def test_valid_json_produces_typed_dict():
    llm = FakeLLM(json.dumps(VALIDO))
    resultado = extraer_metadatos("texto de prueba", "pdf", llm)
    assert resultado == {**VALIDO, "autor": None}
    assert isinstance(resultado["titulo"], str)
    assert isinstance(resultado["tags"], list)
    assert isinstance(resultado["resumen"], str)
    assert isinstance(resultado["conceptos"], list)


def test_prompt_contains_inputs_and_llm_called_once():
    llm = FakeLLM(json.dumps(VALIDO))
    extraer_metadatos("TEXTO_UNICO_DE_PRUEBA", "url", llm)
    assert len(llm.prompts) == 1
    assert "url" in llm.prompts[0]
    assert "TEXTO_UNICO_DE_PRUEBA" in llm.prompts[0]


def test_invalid_json_raises_value_error():
    llm = FakeLLM("esto no es json")
    with pytest.raises(ValueError):
        extraer_metadatos("texto", "pdf", llm)


@pytest.mark.parametrize(
    "datos",
    [
        {"tags": [], "resumen": "r", "conceptos": []},  # falta titulo
        {**VALIDO, "titulo": ["no", "es", "string"]},  # tipo incorrecto
        {**VALIDO, "tags": "no-es-lista"},  # tipo incorrecto
        {**VALIDO, "conceptos": [1, 2]},  # elementos no-string
    ],
)
def test_missing_or_wrongly_typed_keys_raise_value_error(datos):
    llm = FakeLLM(json.dumps(datos))
    with pytest.raises(ValueError):
        extraer_metadatos("texto", "pdf", llm)


def test_extra_keys_are_ignored():
    datos = {**VALIDO, "id": "inyectado", "hash_cuerpo": "sha256:" + "f" * 64}
    llm = FakeLLM(json.dumps(datos))
    resultado = extraer_metadatos("texto", "pdf", llm)
    assert set(resultado) == {"titulo", "tags", "resumen", "conceptos", "autor"}


def test_invalid_tipo_fuente_raises_before_llm():
    llm = FakeLLM(json.dumps(VALIDO))
    with pytest.raises(ValueError):
        extraer_metadatos("texto", "tipo-invalido", llm)
    assert llm.prompts == []


def test_json_wrapped_in_markdown_fence_is_cleaned():
    envuelto = f"```json\n{json.dumps(VALIDO, ensure_ascii=False)}\n```"
    resultado = extraer_metadatos("texto", "pdf", FakeLLM(envuelto))
    assert resultado == {**VALIDO, "autor": None}


def test_json_with_conversational_text_is_cleaned():
    respuesta = (
        "Claro, aquí tienes el resultado:\n"
        f"{json.dumps(VALIDO, ensure_ascii=False)}\n"
        "Espero que te sea útil."
    )
    resultado = extraer_metadatos("texto", "pdf", FakeLLM(respuesta))
    assert resultado == {**VALIDO, "autor": None}


def test_invalid_json_error_includes_raw_response_preview():
    respuesta = "respuesta rota del modelo que no contiene JSON"
    with pytest.raises(ValueError, match="Respuesta cruda"):
        extraer_metadatos("texto", "pdf", FakeLLM(respuesta))


def test_prompt_forbids_markdown_fences_and_extra_text():
    llm = FakeLLM(json.dumps(VALIDO))
    extraer_metadatos("texto", "pdf", llm)
    assert "ÚNICAMENTE" in llm.prompts[0]
    assert "```json" in llm.prompts[0]


def test_json_conversational_with_fence_is_cleaned():
    respuesta = (
        "Aquí tienes tu JSON:\n"
        '```json\n{"titulo": "test", "tags": [], "resumen": "x", '
        '"conceptos": []}\n```'
    )
    resultado = extraer_metadatos("texto", "pdf", FakeLLM(respuesta))
    assert resultado == {
        "titulo": "test",
        "tags": [],
        "resumen": "x",
        "conceptos": [],
        "autor": None,
    }


def test_missing_keys_error_shows_cleaned_response():
    respuesta = '{"foo": "bar", "baz": 1}'
    with pytest.raises(ValueError, match="Respuesta limpia recibida"):
        extraer_metadatos("texto", "pdf", FakeLLM(respuesta))


def test_fenced_json_wins_over_stray_braces_in_prose():
    respuesta = (
        "El documento menciona {cosas} y {más cosas}.\n"
        '```json\n{"titulo": "test", "tags": ["a"], "resumen": "x", '
        '"conceptos": []}\n```\n'
        "Fin del texto con otra llave {suelta}."
    )
    resultado = extraer_metadatos("texto", "pdf", FakeLLM(respuesta))
    assert resultado["titulo"] == "test"


def test_prompt_contains_few_shot_example():
    llm = FakeLLM(json.dumps(VALIDO))
    extraer_metadatos("texto", "pdf", llm)
    assert "EJEMPLO DE SALIDA REQUERIDA" in llm.prompts[0]
    assert '"titulo": "Título del documento"' in llm.prompts[0]


def test_tags_slugified_and_concepts_preserve_original_form():
    respuesta = json.dumps(
        {
            "titulo": "Anarcocapitalismo",
            "tags": ["Libertad Económica", "ANARCO-capitalismo"],
            "resumen": "Resumen.",
            "conceptos": ["Ética Aplicada", "???", "A"],
        }
    )
    resultado = extraer_metadatos("texto", "pdf", FakeLLM(respuesta))
    assert resultado["tags"] == ["libertad-economica", "anarco-capitalismo"]
    assert resultado["conceptos"] == ["Ética Aplicada"]


def test_prompt_contains_anti_noise_instruction():
    llm = FakeLLM(json.dumps(VALIDO))
    extraer_metadatos("texto", "pdf", llm)
    assert "Ignora cabeceras" in llm.prompts[0]
    assert "pies de página" in llm.prompts[0]


def test_autor_is_extracted():
    respuesta = json.dumps({**VALIDO, "autor": ["Friedrich A. Hayek"]})
    resultado = extraer_metadatos("texto", "pdf", FakeLLM(respuesta))
    assert resultado["autor"] == ["Friedrich A. Hayek"]


def test_missing_autor_yields_none():
    resultado = extraer_metadatos("texto", "pdf", FakeLLM(json.dumps(VALIDO)))
    assert resultado["autor"] is None


def test_autor_string_is_coerced_to_single_element_list():
    respuesta = json.dumps({**VALIDO, "autor": "Friedrich A. Hayek"})
    resultado = extraer_metadatos("texto", "pdf", FakeLLM(respuesta))
    assert resultado["autor"] == ["Friedrich A. Hayek"]


def test_invalid_autor_type_raises():
    respuesta = json.dumps({**VALIDO, "autor": [1, 2]})
    with pytest.raises(ValueError, match="autor"):
        extraer_metadatos("texto", "pdf", FakeLLM(respuesta))


def test_prompt_requests_autor():
    llm = FakeLLM(json.dumps(VALIDO))
    extraer_metadatos("texto", "pdf", llm)
    assert '"autor"' in llm.prompts[0]
    assert '"autor": ["Friedrich A. Hayek"]' in llm.prompts[0]


_SEPARADOR = "\n\nTEXTO — CONTINUACIÓN (para RESUMEN y CONCEPTOS):\n"


class FakeLLMPorVentana:
    """Simula un 7B: toma título/autor de la portada si la instrucción existe.

    Si la instrucción anti-distracción falta, se comporta como el modelo del
    incidente: cae en la página final "En la misma colección".
    """

    def __init__(self):
        self.prompts: list[str] = []

    def generar(self, prompt: str) -> str:
        self.prompts.append(prompt)
        portada = prompt.split(_SEPARADOR, maxsplit=1)[0]
        if "IGNORA COMPLETAMENTE" in prompt:
            autor = re.search(r"Autor: (.+)", portada).group(1).strip()
            titulo = re.search(r"Título: (.+)", portada).group(1).strip()
        else:
            autor = re.search(r"En la misma colección: (.+)", prompt).group(1).strip()
            titulo = "Colección"
        return json.dumps(
            {
                "titulo": titulo,
                "autor": [autor],
                "tags": ["socialismo"],
                "resumen": "Crítica del socialismo.",
                "conceptos": ["socialismo", "propiedad-privada"],
            }
        )


def test_golden_window_prefers_portada_over_final_collection_page():
    principio = "Título: Socialismo\nAutor: Ludwig von Mises\n"
    distraccion = "\nEn la misma colección: Murray N. Rothbard\n"
    # La distracción cae dentro de la ventana (15000), el señuelo fuera.
    texto = (
        principio
        + "Palabra de relleno sobre economía y libertad. " * 90
        + distraccion
        + "Contenido del libro. " * 600
        + "\nAUTOR SECRETO: Decoy Author\n"
    )
    assert len(texto) > 15000
    assert texto.index("En la misma colección") < 15000
    assert texto.index("Decoy Author") > 15000

    llm = FakeLLMPorVentana()
    resultado = extraer_metadatos(texto, "pdf", llm)

    assert resultado["autor"] == ["Ludwig von Mises"]
    assert resultado["titulo"] == "Socialismo"
    prompt = llm.prompts[0]
    assert "Título: Socialismo" in prompt
    assert "En la misma colección: Murray N. Rothbard" in prompt
    assert "IGNORA COMPLETAMENTE" in prompt
    assert "Decoy Author" not in prompt


def test_short_text_is_not_duplicated_in_prompt():
    texto = "TEXTO_UNICO_DE_PRUEBA " * 100  # < 4000: un único bloque
    llm = FakeLLM(json.dumps(VALIDO))
    extraer_metadatos(texto, "pdf", llm)
    assert llm.prompts[0].count("TEXTO_UNICO_DE_PRUEBA") == 100
    assert "TEXTO — PRINCIPIO DEL DOCUMENTO" not in llm.prompts[0]
