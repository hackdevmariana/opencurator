"""Tests for extraer_metadatos.

Spec: openspec/changes/add-ingestion-core/specs/core-ingestion/spec.md
"""

import json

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
    assert resultado == VALIDO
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
    assert set(resultado) == {"titulo", "tags", "resumen", "conceptos"}


def test_invalid_tipo_fuente_raises_before_llm():
    llm = FakeLLM(json.dumps(VALIDO))
    with pytest.raises(ValueError):
        extraer_metadatos("texto", "tipo-invalido", llm)
    assert llm.prompts == []
