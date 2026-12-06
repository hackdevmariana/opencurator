"""Semantic metadata extraction through an injected LLM.

Spec: openspec/changes/add-ingestion-core/specs/core-ingestion/spec.md
"""

import json
import re
from typing import Any, Dict, get_args

from schemas.documento import slugificar
from schemas.enums import TipoFuenteItem

from .llm_provider import LLMProvider

_CLAVES_SEMANTICAS = ("titulo", "tags", "resumen", "conceptos")

_LIMITE_PORTADA = 4000  # Título y autor viven en los primeros caracteres
_LIMITE_CUERPO = 15000  # Ventana total para resumen y conceptos


def _construir_prompt(
    texto_portada: str, texto_cuerpo: str, tipo_fuente: str
) -> str:
    resto = texto_cuerpo[len(texto_portada) :]
    if resto:
        bloques_texto = (
            "TEXTO — PRINCIPIO DEL DOCUMENTO (para TÍTULO y AUTOR):\n"
            f"{texto_portada}\n\n"
            "TEXTO — CONTINUACIÓN (para RESUMEN y CONCEPTOS):\n"
            f"{resto}"
        )
    else:
        bloques_texto = f"Texto:\n{texto_portada}"

    return (
        "Eres un curador de conocimiento. Analiza el siguiente texto extraído de "
        f"una fuente de tipo '{tipo_fuente}' y responde SOLO con un objeto JSON "
        "válido que tenga exactamente estas claves:\n"
        '- "titulo": string con un título descriptivo\n'
        '- "tags": lista de etiquetas cortas (strings)\n'
        '- "resumen": string con un resumen de una o dos frases\n'
        '- "conceptos": lista de conceptos clave (strings)\n'
        '- "autor": lista con el nombre completo del autor o autores (strings); '
        "usa [] si no hay autor identificable\n\n"
        f"Tipo de fuente: {tipo_fuente}\n\n"
        f"{bloques_texto}\n\n"
        "IMPORTANTE: Devuelve ÚNICAMENTE un objeto JSON válido. "
        "NO incluyas bloques de código markdown (```json), NO incluyas texto "
        "explicativo antes o después. Si no puedes cumplir esto, la función "
        "fallará.\n\n"
        "EJEMPLO DE SALIDA REQUERIDA (Devuelve SOLO esto, sin texto adicional):\n"
        "{\n"
        '  "titulo": "Título del documento",\n'
        '  "autor": ["Friedrich A. Hayek"],\n'
        '  "tags": ["etiqueta1", "etiqueta2"],\n'
        '  "resumen": "Resumen conciso del contenido en 2 o 3 frases.",\n'
        '  "conceptos": ["concepto clave 1", "concepto clave 2"]\n'
        "}\n\n"
        "IMPORTANTE: Ignora cabeceras, pies de página, publicidad, menús de "
        "navegación o textos repetitivos de la revista. Céntrate exclusivamente "
        "en el título real y el cuerpo principal del texto para generar el "
        "resumen y los conceptos.\n\n"
        "El TÍTULO y el AUTOR reales del documento se encuentran al PRINCIPIO "
        "del texto proporcionado. IGNORA COMPLETAMENTE las secciones finales "
        "como 'En la misma colección', 'Catálogo de la editorial', 'Índice' o "
        "'Créditos' para determinar el título y el autor. Usa el resto del texto "
        "solo para generar el resumen y los conceptos."
    )


def _limpiar_respuesta(respuesta: str) -> str:
    """Extract the JSON object from an LLM response that may add noise."""
    # 1. Explicit ```json ... ``` block (braces inside strings are safe: the
    #    non-greedy group must end right before the closing fence).
    bloque = re.search(r"```json\s*(\{.*?\})\s*```", respuesta, re.DOTALL)
    if bloque:
        return bloque.group(1)

    # 2. Remove any residual fence or conversational opening/closing text.
    sin_fences = re.sub(r"^.*?```json\s*", "", respuesta, flags=re.DOTALL)
    sin_fences = re.sub(r"\s*```.*$", "", sin_fences, flags=re.DOTALL).strip()

    # 3. Only accept the whole cleaned response when it is a single JSON object,
    #    so stray braces in prose are not captured.
    completo = re.search(r"^\s*\{.*\}\s*$", sin_fences, re.DOTALL)
    if completo:
        return completo.group(0).strip()

    # 4. Last resort: from the first '{' to the last '}'.
    coincidencia = re.search(r"\{.*\}", sin_fences, re.DOTALL)
    if coincidencia:
        return coincidencia.group(0)
    return sin_fences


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

    ``titulo``, ``tags``, ``resumen`` and ``conceptos`` are required; ``autor``
    is optional (``None`` when absent, single strings are coerced to a list).
    Any other key proposed by the model is ignored.
    """
    tipos_validos = get_args(TipoFuenteItem)
    if tipo_fuente not in tipos_validos:
        raise ValueError(
            f"tipo_fuente inválido: '{tipo_fuente}'. Debe ser uno de: {tipos_validos}"
        )

    prompt = _construir_prompt(
        texto_crudo[:_LIMITE_PORTADA], texto_crudo[:_LIMITE_CUERPO], tipo_fuente
    )
    respuesta = llm.generar(prompt)
    respuesta_limpia = _limpiar_respuesta(respuesta)

    try:
        datos = json.loads(respuesta_limpia)
    except (json.JSONDecodeError, TypeError) as exc:
        raise ValueError(
            f"JSON inválido tras limpieza. Respuesta cruda: {str(respuesta)[:300]}"
        ) from exc

    if not isinstance(datos, dict):
        raise ValueError("La respuesta del LLM debe ser un objeto JSON")

    faltantes = [clave for clave in _CLAVES_SEMANTICAS if clave not in datos]
    if faltantes:
        raise ValueError(
            f"Faltan claves semánticas en la respuesta del LLM: {faltantes}. "
            f"Respuesta limpia recibida: {respuesta_limpia[:500]}..."
        )

    _validar_tipos(datos)
    tags = [slug for tag in datos["tags"] if (slug := slugificar(tag))]
    conceptos = []
    for concepto in datos["conceptos"]:
        limpio = concepto.strip()
        if len(slugificar(limpio)) >= 2:
            conceptos.append(limpio)
    autores = datos.get("autor")
    if isinstance(autores, str):
        autores = [autores]
    elif autores is not None and not (
        isinstance(autores, list) and all(isinstance(x, str) for x in autores)
    ):
        raise ValueError("'autor' debe ser una lista de strings")
    return {
        "titulo": datos["titulo"],
        "tags": tags,
        "resumen": datos["resumen"],
        "conceptos": conceptos,
        "autor": autores,
    }
