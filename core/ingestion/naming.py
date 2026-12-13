"""Pure function to suggest document ID from semantic filename.

Spec: openspec/changes/2026-12-13-fix-ingest-batch-and-quarantine/specs/core-ingestion/spec.md
"""

from __future__ import annotations

import re
import unicodedata
from pathlib import Path


def sugerir_id_desde_nombre(ruta: Path) -> str | None:
    """Derive a normalized ID from a semantic filename like ``Autor__Titulo.pdf``.

    Returns ``None`` when the stem does not contain ``__`` or the normalized
    result would be empty. Preserves the double-underscore separator between
    author and title, splitting on the LAST ``__`` so that multi-word authors
    (``Joseph__Alois__Schumpeter__Titulo``) are handled correctly.
    """
    stem = ruta.stem
    if "__" not in stem:
        return None

    # Split on the LAST "__" so the title is the final segment
    partes = stem.rsplit("__", 1)
    if len(partes) != 2:
        return None

    autor, titulo = partes

    def _normalizar(texto: str) -> str:
        # NFKD decomposition to strip accents
        sin_tildes = unicodedata.normalize("NFKD", texto)
        sin_tildes = sin_tildes.encode("ascii", "ignore").decode("ascii")
        # Lowercase
        minusculas = sin_tildes.lower()
        # Remove punctuation (commas, dots, parens, etc.) but keep word chars and spaces
        sin_puntuacion = re.sub(r"[^\w\s]", "", minusculas)
        # Collapse spaces and underscores to single hyphen
        normalizado = re.sub(r"[\s_]+", "-", sin_puntuacion)
        return normalizado.strip("-")

    autor_norm = _normalizar(autor)
    titulo_norm = _normalizar(titulo)

    if not autor_norm or not titulo_norm:
        return None

    return f"{autor_norm}__{titulo_norm}"
