"""Pure conversion functions for external sources (PDF and URL).

Spec: openspec/changes/add-ingestion-core/specs/core-ingestion/spec.md
"""

from pathlib import Path

import trafilatura
from markitdown import MarkItDown


def convertir_pdf(ruta: str) -> tuple[str, str]:
    """Convert a local PDF to ``(cuerpo_markdown, texto_crudo)``.

    MarkItDown produces a single Markdown artifact, so both tuple elements carry
    the same converted text. This function never writes files.
    """
    path = Path(ruta)
    if not path.is_file():
        raise FileNotFoundError(f"No existe el archivo: {ruta}")

    resultado = MarkItDown(enable_plugins=False).convert(str(path))
    contenido = resultado.text_content or ""
    if not contenido.strip():
        raise ValueError(f"La conversión de '{ruta}' no produjo texto")
    return contenido, contenido


def convertir_url(url: str) -> tuple[str, str]:
    """Extract a URL to ``(cuerpo_markdown, texto_crudo)`` using trafilatura.

    This function never writes files. Extraction failures surface as exceptions;
    a failed download or empty extraction raises ``ValueError``.
    """
    descargado = trafilatura.fetch_url(url)
    if descargado is None:
        raise ValueError(f"No se pudo descargar la URL: {url}")

    cuerpo_markdown = trafilatura.extract(descargado, url=url, output_format="markdown")
    texto_crudo = trafilatura.extract(descargado, url=url, output_format="txt")

    if not cuerpo_markdown or not cuerpo_markdown.strip():
        raise ValueError(f"La extracción de '{url}' no produjo Markdown")
    if not texto_crudo or not texto_crudo.strip():
        raise ValueError(f"La extracción de '{url}' no produjo texto")
    return cuerpo_markdown, texto_crudo
