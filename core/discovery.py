"""Descubrimiento de entidades (Autores/Obras/Conceptos) en documentos Markdown.

Spec: openspec/changes/add-discover-command/specs/core-discovery/spec.md
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from core.ingestion.llm_provider import LLMProvider
from schemas.documento import DocumentoMetadata

MAX_CHARS_DESCUBRIMIENTO = 6000


@dataclass(frozen=True)
class EntidadesDescubiertas:
    """Entidades detectadas en un documento."""

    autores: tuple[str, ...]
    obras: tuple[str, ...]
    conceptos: tuple[str, ...]


def prompt_descubrimiento(texto: str) -> str:
    """Construye el prompt estricto de descubrimiento de entidades.

    Filtro de ruido: ignora nombres propios incidentales (p. ej. "Juan comentó…")
    y se centra en Autores/Pensadores, Obras y Conceptos Técnicos.
    """
    texto = texto[:MAX_CHARS_DESCUBRIMIENTO]
    return (
        "Analiza el siguiente texto y extrae las entidades relevantes para un "
        "catálogo de conocimiento.\n\n"
        "Reglas estrictas:\n"
        "- IGNORA nombres propios incidentales que solo aparecen de pasada "
        "(por ejemplo, un nombre mencionado solo en \"Juan comentó…\" o en una "
        "anécdota sin relevancia intelectual).\n"
        "- Céntrate SOLO en: Autores/Pensadores (personas con ideas/obras "
        "citadas), Obras (libros, artículos, textos con título relevante) y "
        "Conceptos Técnicos (términos o ideas centrales del texto).\n"
        "- No inventes entidades que no aparezcan en el texto.\n\n"
        "IMPORTANTE: responde SOLO con un JSON válido, sin texto adicional, sin "
        "markdown. La forma exacta es:\n"
        '{"autores": ["Nombre Autor", ...], "obras": ["Título de obra", ...], '
        '"conceptos": ["concepto técnico", ...]}\n'
        "Las tres claves deben existir siempre (usa listas vacías si no hay).\n\n"
        "Texto a analizar:\n"
        "---\n"
        f"{texto}\n"
        "---"
    )


def descubrir_entidades(texto: str, llm: LLMProvider) -> EntidadesDescubiertas:
    """Extrae entidades del texto con el LLM.

    Lanza ``ValueError`` si la respuesta no es JSON utilizable o si las tres
    claves no existen como listas de strings no vacíos. Nunca devuelve un
    fallback silencioso.
    """
    respuesta = llm.generar(prompt_descubrimiento(texto))
    datos = _extraer_json(respuesta)
    return _validar_entidades(datos)


def _extraer_json(respuesta: str) -> dict:
    """Parsea el JSON de la respuesta, tolerando code fences."""
    limpio = respuesta.strip()
    if limpio.startswith("```"):
        lineas = [l for l in limpio.splitlines() if not l.strip().startswith("```")]
        limpio = "\n".join(lineas).strip()
    inicio = limpio.find("{")
    fin = limpio.rfind("}")
    if inicio == -1 or fin == -1 or fin < inicio:
        raise ValueError("La respuesta del LLM no contiene un JSON de descubrimiento.")
    bloque = limpio[inicio : fin + 1]
    try:
        datos = json.loads(bloque)
    except json.JSONDecodeError as exc:
        raise ValueError("La respuesta del LLM no es JSON válido.") from exc
    if not isinstance(datos, dict):
        raise ValueError("La respuesta del LLM no es un objeto JSON.")
    return datos


def _validar_entidades(datos: dict) -> EntidadesDescubiertas:
    """Valida el dict JSON y devuelve ``EntidadesDescubiertas``."""
    obligatorias = ("autores", "obras", "conceptos")
    for clave in obligatorias:
        if clave not in datos:
            raise ValueError(f"El JSON de descubrimiento debe incluir la clave '{clave}'.")
        valor = datos[clave]
        if not isinstance(valor, list):
            raise ValueError(f"'{clave}' debe ser una lista.")
        for elemento in valor:
            if not isinstance(elemento, str) or not elemento.strip():
                raise ValueError(
                    f"'{clave}' debe contener solo strings no vacíos."
                )
    return EntidadesDescubiertas(
        autores=tuple(v.strip() for v in datos["autores"]),
        obras=tuple(v.strip() for v in datos["obras"]),
        conceptos=tuple(v.strip() for v in datos["conceptos"]),
    )


def fusionar_entidades(
    existentes: list[str] | tuple[str, ...],
    nuevas: list[str] | tuple[str, ...],
) -> list[str]:
    """Une entidades deduplicando case-insensitivamente y ordenando casefold.

    Idempotente: volver a fusionar el resultado no añade nada.
    """
    vistos: dict[str, str] = {}
    for nombre in list(existentes) + list(nuevas):
        if not isinstance(nombre, str):
            continue
        limpio = nombre.strip()
        if not limpio:
            continue
        clave = limpio.casefold()
        if clave not in vistos:
            vistos[clave] = limpio
        else:
            # preferir la grafía con mayúsculas si la vista es todo minúsculas
            actual = vistos[clave]
            if actual == actual.casefold() and limpio != limpio.casefold():
                vistos[clave] = limpio
    return sorted(vistos.values(), key=str.casefold)


def extraer_cuerpo(texto: str) -> str:
    """Devuelve el cuerpo exacto tras la línea de cierre del frontmatter.

    A diferencia de ``texto.split("---", 2)``, no consume el salto de línea
    que termina el delimitador; por eso permite reconstruir el archivo con
    ``DocumentoMetadata.to_frontmatter() + cuerpo`` sin alterar los bytes del
    cuerpo. Devuelve ``""`` si no hay frontmatter válido.
    """
    lineas = texto.splitlines(keepends=True)
    if not lineas or lineas[0].strip() != "---":
        return ""
    try:
        fin = next(
            indice
            for indice, linea in enumerate(lineas[1:], start=1)
            if linea.strip() == "---"
        )
    except StopIteration:
        return ""
    return "".join(lineas[fin + 1 :])


def inyectar_entidades(
    ruta: Path, detectadas: EntidadesDescubiertas
) -> bool:
    """Inyecta la unión de entidades en el frontmatter de ``ruta``.

    Reescribe solo el frontmatter (preserva el cuerpo byte a byte). No toca
    ``fecha_modificacion`` ni ``hash_cuerpo``. Devuelve ``False`` y no
    reescribe si no hay nada nuevo. Lanza ``ValueError`` si no hay frontmatter
    válido.
    """
    texto = ruta.read_text(encoding="utf-8")
    try:
        doc = DocumentoMetadata.desde_markdown(texto)
    except Exception as exc:
        raise ValueError(f"Frontmatter inválido en '{ruta.name}': {exc}") from exc

    # cuerpo byte a byte: solo se reemplaza el bloque YAML
    cuerpo = extraer_cuerpo(texto)

    nuevas = list(detectadas.autores) + list(detectadas.obras) + list(detectadas.conceptos)
    fusionadas = fusionar_entidades(doc.entidades, nuevas)
    if fusionadas == list(doc.entidades):
        return False

    doc.entidades = fusionadas
    ruta.write_text(doc.to_frontmatter() + cuerpo, encoding="utf-8")
    return True
