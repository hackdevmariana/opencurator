"""Semantic metadata extraction through an injected LLM.

Spec: openspec/changes/add-ingestion-core/specs/core-ingestion/spec.md
"""

import json
from typing import Any, Dict, get_args

from schemas.enums import TipoFuenteItem

from .llm_provider import LLMProvider

_CLAVES_SEMANTICAS = ("titulo", "tags", "resumen", "conceptos")


def _construir_prompt(texto_crudo: str, tipo_fuente: str) -> str:
    return (
        "Eres un curador de conocimiento. Analiza el siguiente texto extraído de "
        f"una fuente de tipo '{tipo_fuente}' y responde SOLO con un objeto JSON "
        "válido que tenga exactamente estas claves:\n"
        '- "titulo": string con un título descriptivo\n'
        '- "tags": lista de etiquetas cortas (strings)\n'
        '- "resumen": string con un resumen de una o dos frases\n'
        '- "conceptos": lista de conceptos clave (strings)\n\n'
        f"Tipo de fuente: {tipo_fuente}\n\n"
        f"Texto:\n{texto_crudo}"
    )


def _validar_tipos(datos: Dict[str, Any]) -> None:
    if not isinstance(datos["titulo"], str):
        raise ValueError("'titulo' debe ser un string")
    if not isinstance(datos["resumen"], str):
        raise ValueError("'resumen' debe ser un string")
    for clave in ("tags", "conceptos"):
        valor = datos[clave]
        if not isinstance(valor, list) or not all(isinstance(x, str) for x in valor):
            raise ValueError(f"'{clave}' debe ser una lista de strings")


def extraer_metadatos(
    texto_crudo: str, tipo_fuente: str, llm: LLMProvider
) -> Dict[str, Any]:
    """Ask the injected LLM for semantic metadata and return the validated dict.

    Only ``titulo``, ``tags``, ``resumen`` and ``conceptos`` are returned; any
    other key proposed by the model is ignored.
    """
    tipos_validos = get_args(TipoFuenteItem)
    if tipo_fuente not in tipos_validos:
        raise ValueError(
            f"tipo_fuente inválido: '{tipo_fuente}'. Debe ser uno de: {tipos_validos}"
        )

    prompt = _construir_prompt(texto_crudo, tipo_fuente)
    respuesta = llm.generar(prompt)

    try:
        datos = json.loads(respuesta)
    except (json.JSONDecodeError, TypeError) as exc:
        raise ValueError(f"La respuesta del LLM no es JSON válido: {exc}") from exc

    if not isinstance(datos, dict):
        raise ValueError("La respuesta del LLM debe ser un objeto JSON")

    faltantes = [clave for clave in _CLAVES_SEMANTICAS if clave not in datos]
    if faltantes:
        raise ValueError(
            f"Faltan claves semánticas en la respuesta del LLM: {faltantes}"
        )

    _validar_tipos(datos)
    return {clave: datos[clave] for clave in _CLAVES_SEMANTICAS}
