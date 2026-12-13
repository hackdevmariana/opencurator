"""Extracción de autor y título de un PDF con el LLM, para renombrado masivo.

Spec: openspec/changes/2026-12-12-add-rename-pdfs/specs/core-extraction/spec.md
"""

from __future__ import annotations

import json
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Literal
import logging

from pypdf import PdfReader

from core.ingestion.llm_provider import LLMProvider
from core.ingestion.metadata import _limpiar_respuesta

PAGINAS_LEIDAS = 3
_LIMITE_TEXTO = 6000
_CARACTERES_PELIGROSOS = re.compile(r'[<>:"/\\|?*.\x00-\x1f]')

MotivoError = Literal["sin_texto", "json_invalido", "campos_vacios"]

logging.getLogger("pypdf").setLevel(logging.ERROR)

@dataclass(frozen=True)
class ExtraccionPdf:
    """Autor y título propuestos por el LLM para un PDF."""

    autor: str
    titulo: str


class ErrorExtraccion(ValueError):
    """Problema recuperable de un PDF concreto.

    Sigue siendo un ``ValueError`` (mandato AGENTS: un fallo de JSON no puede
    parecer "no hay resultados"), pero el CLI lo distingue de los fallos de
    transporte del LLM para seguir con el resto del lote.
    """

    def __init__(self, motivo: MotivoError, detalle: str = "") -> None:
        self.motivo = motivo
        super().__init__(detalle or motivo)


def _texto_paginas(ruta: Path, paginas: int = PAGINAS_LEIDAS) -> str:
    try:
        lector = PdfReader(str(ruta))
        textos = []
        for pagina in lector.pages[:paginas]:
            # Probar modo layout primero (más robusto)
            texto = pagina.extract_text(extraction_mode="layout") or ""
            if not texto.strip():
                # Fallback al modo por defecto
                texto = pagina.extract_text() or ""
            textos.append(texto)
        return "\n".join(textos).strip()
    except Exception:
        return ""

_REGLA_AUTOR = (
    "CRITICAL: Extract the AUTHOR who wrote the document, not the subject "
    "discussed. If the filename suggests an author (e.g., 'Mueller - "
    "Menger.pdf'), the author is Mueller. If unsure, return empty fields "
    "rather than guessing."
)


def _construir_prompt(texto: str, nombre_archivo: str = "") -> str:
    partes = [
        "Eres un bibliotecario experto. Analiza el texto extraído de un PDF y "
        "extrae el AUTOR y TÍTULO del libro o documento principal.",
        (
            "REGLAS CRÍTICAS:\n"
            "1. Si el texto menciona a un autor famoso en el contexto de ser "
            "el autor de la obra (no alguien que lo cita), ese es el autor.\n"
            "2. Ignora autores de artículos secundarios que analizan al autor "
            "principal.\n"
            "3. El título debe ser el del libro/documento principal, no el de "
            "un artículo que lo analiza.\n"
            "4. Responde SOLO con JSON válido: {\"autor\": \"Nombre del "
            "autor\", \"titulo\": \"Título del libro\"}\n"
            "5. Si no estás seguro, responde con campos vacíos: "
            "{\"autor\": \"\", \"titulo\": \"\"}"
        ),
        _REGLA_AUTOR,
    ]
    if nombre_archivo:
        partes.append(f"El nombre del fichero es '{Path(nombre_archivo).stem}'.")
    partes.append(f"TEXTO (primeras {PAGINAS_LEIDAS} páginas):\n{texto}")
    return "\n\n".join(partes)


def extraer_metadatos_pdf(ruta: Path, llm: LLMProvider) -> ExtraccionPdf:
    """Extract ``autor`` and ``titulo`` from the first pages of ``ruta``.

    Never writes, renames or moves files. Per-file problems raise
    :class:`ErrorExtraccion` with a ``motivo``; transport failures from
    ``llm.generar`` propagate unchanged.
    """
    texto = _texto_paginas(ruta)[:_LIMITE_TEXTO]
    if not texto.strip():
        raise ErrorExtraccion(
            "sin_texto",
            f"El PDF '{ruta.name}' no tiene texto en las primeras "
            f"{PAGINAS_LEIDAS} páginas",
        )

    respuesta = llm.generar(_construir_prompt(texto, ruta.name))
    try:
        datos = json.loads(_limpiar_respuesta(respuesta))
    except (json.JSONDecodeError, TypeError) as exc:
        raise ErrorExtraccion(
            "json_invalido",
            f"JSON inválido tras limpieza. Respuesta cruda: {str(respuesta)[:300]}",
        ) from exc

    if not isinstance(datos, dict):
        raise ErrorExtraccion(
            "json_invalido", "La respuesta del LLM debe ser un objeto JSON"
        )

    autor = datos.get("autor")
    titulo = datos.get("titulo")
    if not (
        isinstance(autor, str)
        and autor.strip()
        and isinstance(titulo, str)
        and titulo.strip()
    ):
        raise ErrorExtraccion(
            "campos_vacios",
            f"El LLM no devolvió 'autor' y 'titulo' no vacíos: {datos}",
        )

    return ExtraccionPdf(autor=autor.strip(), titulo=titulo.strip())


def _limpiar_parte(texto: str) -> str:
    """Strip accents, drop unsafe chars, spaces to ``_`` and trim ``_``."""
    sin_tildes = unicodedata.normalize("NFKD", texto)
    sin_tildes = sin_tildes.encode("ascii", "ignore").decode("ascii")
    sin_tildes = _CARACTERES_PELIGROSOS.sub("", sin_tildes)
    sin_tildes = re.sub(r"\s+", "_", sin_tildes.strip())
    return re.sub(r"_{2,}", "_", sin_tildes).strip("_")


def construir_nombre_pdf(autor: str, titulo: str) -> str:
    """Build ``Autor__Titulo.pdf`` keeping letter case, without accents."""
    return f"{_limpiar_parte(autor)}__{_limpiar_parte(titulo)}.pdf"
