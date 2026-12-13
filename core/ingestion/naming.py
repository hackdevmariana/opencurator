"""Semantic id suggestions derived from file names.

Spec: openspec/changes/2026-12-13-fix-ingest-batch-and-quarantine/specs/core-ingestion/spec.md
"""

from pathlib import Path
from typing import Optional

from schemas.documento import DocumentoMetadata


def sugerir_id_desde_nombre(ruta: Path) -> Optional[str]:
    """Return the id encoded in an ``Autor__Titulo.pdf`` stem, if any.

    Pure function (no I/O, no LLM). The stem must contain the ``__``
    separator used by ``rename-pdfs``; the resulting id follows the standard
    slug convention (lowercase, no accents, separators collapsed to ``-``).
    Returns ``None`` when the stem has no separator or normalizes to nothing.
    """
    stem = ruta.stem
    if "__" not in stem:
        return None
    identificador = DocumentoMetadata.generar_id(stem)
    return identificador or None
