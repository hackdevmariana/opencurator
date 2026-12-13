"""Pure conversion functions for external sources (PDF and URL).

Spec: openspec/changes/add-ingestion-core/specs/core-ingestion/spec.md
"""

from pathlib import Path

import trafilatura
from markitdown import MarkItDown

# Importamos los límites y la excepción de markitdown
try:
    from markitdown._pdf_limits import PdfLimits, ResourceLimitExceeded
except ImportError:
    PdfLimits = None
    ResourceLimitExceeded = Exception


def convertir_pdf(ruta: str) -> tuple[str, str]:
    """Convert a local PDF to ``(cuerpo_markdown, texto_crudo)``.

    MarkItDown produces a single Markdown artifact, so both tuple elements carry
    the same converted text. This function never writes files.
    """
    path = Path(ruta)
    if not path.is_file():
        raise FileNotFoundError(f"No existe el archivo: {ruta}")

    # Configuramos límites más altos para libros grandes
    kwargs = {}
    if PdfLimits is not None:
        kwargs["pdf_limits"] = PdfLimits(
            max_total_chars=5_000_000, 
            max_chars_per_page=50_000
        )

    try:
        resultado = MarkItDown(enable_plugins=False).convert(str(path), **kwargs)
    except ResourceLimitExceeded:
        raise ValueError(
            f"El PDF '{ruta.name}' excede el límite de caracteres. "
            "Divídelo en capítulos o pásalo a OCR manualmente."
        )
    except Exception as e:
        # Captura cualquier otro error interno de markitdown (ej. PDFs corruptos)
        raise ValueError(f"Error interno al convertir '{ruta.name}': {type(e).__name__}")

    contenido = resultado.text_content or ""
    if not contenido.strip():
        raise ValueError(
            f"La conversión de '{ruta.name}' no produjo texto. "
            "Probablemente es un PDF escaneado (imagen). Pásalo a OCR manualmente."
        )
        
    return contenido, contenido


def convertir_url(url: str) -> tuple[str, str]:
    """Extract a URL to ``(cuerpo_markdown, texto_crudo)`` using trafilatura."""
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
