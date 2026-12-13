"""Normalización de autores a partir de los perfiles del proyecto.

Solo lectura: compara el autor propuesto por el LLM contra la `entidad` y
las `variantes` declaradas en `_meta/perfiles/*.md`.

Spec: openspec/changes/2026-12-12-add-author-normalization-rename-pdfs/specs/core-extraction/spec.md
"""

from __future__ import annotations

import unicodedata
from pathlib import Path
from typing import List, Optional, Tuple

import yaml


def _clave(texto: str) -> str:
    """Clave de comparación: NFKD → ASCII → minúsculas → espacios colapsados."""
    descompuesto = unicodedata.normalize("NFKD", texto)
    sin_tildes = descompuesto.encode("ascii", "ignore").decode("ascii")
    return " ".join(sin_tildes.lower().split())


def _entidad_y_variantes(contenido: str) -> Optional[Tuple[str, List[str]]]:
    """Extrae ``(entidad, variantes)`` del frontmatter, o ``None`` si es ilegible."""
    if not contenido.startswith("---"):
        return None
    partes = contenido.split("---", 2)
    if len(partes) < 3:
        return None
    try:
        datos = yaml.safe_load(partes[1])
    except yaml.YAMLError:
        return None
    if not isinstance(datos, dict):
        return None

    entidad = datos.get("entidad")
    if not isinstance(entidad, str) or not entidad.strip():
        return None

    crudas = datos.get("variantes")
    variantes = [
        variante
        for variante in (crudas if isinstance(crudas, list) else [])
        if isinstance(variante, str) and variante.strip()
    ]
    return entidad, variantes


def normalizar_autor_desde_perfiles(
    autor: str, perfiles_dir: Path
) -> Optional[str]:
    """Devuelve la entidad canónica del perfil que casa con ``autor``.

    Lee, en orden alfabético, los ``*.md`` directamente dentro de
    ``perfiles_dir`` y **nunca escribe**. Devuelve ``None`` cuando no hay
    coincidencia exacta (comparación sin tildes ni mayúsculas) o cuando el
    directorio no existe.
    """
    if not autor or not autor.strip():
        return None
    if not perfiles_dir.is_dir():
        return None
    clave_autor = _clave(autor)
    if not clave_autor:
        return None

    for ruta in sorted(perfiles_dir.glob("*.md")):
        try:
            contenido = ruta.read_text(encoding="utf-8")
        except OSError:
            continue
        perfil = _entidad_y_variantes(contenido)
        if perfil is None:
            continue
        entidad, variantes = perfil
        if _clave(entidad) == clave_autor:
            return entidad
        if any(_clave(variante) == clave_autor for variante in variantes):
            return entidad
    return None
