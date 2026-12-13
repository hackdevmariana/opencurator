"""Normalización de autores a partir de los perfiles del proyecto.

Solo lectura: compara el autor propuesto por el LLM contra la `entidad` y
las `variantes` declaradas en `_meta/perfiles/*.md`. Si no hay coincidencia
exacta aplica un fallback por subcadena sobre la `entidad` (clave contenida de
al menos 5 caracteres), exigiendo un único candidato para evitar ambigüedad.

Spec: openspec/changes/2026-12-13-improve-rename-pdfs-accuracy/specs/core-extraction/spec.md
"""

from __future__ import annotations

import unicodedata
from pathlib import Path
from typing import List, Optional, Tuple

import yaml

LONGITUD_MINIMA = 5
"""Longitud mínima de la clave contenida para el fallback por subcadena."""


def _es_candidata_por_subcadena(clave_autor: str, clave_entidad: str) -> bool:
    """``True`` si una clave contiene a la otra con al menos 5 caracteres."""
    if not clave_autor or not clave_entidad:
        return False
    if min(len(clave_autor), len(clave_entidad)) < LONGITUD_MINIMA:
        return False
    return clave_autor in clave_entidad or clave_entidad in clave_autor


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
    ``perfiles_dir`` y **nunca escribe**. Primero busca una coincidencia exacta
    (sin tildes ni mayúsculas) contra ``entidad`` o ``variantes``; si no la hay,
    aplica un fallback por subcadena sobre ``entidad`` en ambas direcciones,
    exigiendo que la clave contenida tenga al menos ``LONGITUD_MINIMA``
    caracteres. Un único candidato se devuelve; varios candidatos (ambigüedad)
    o ninguno devuelven ``None``, igual que un directorio inexistente.
    """
    if not autor or not autor.strip():
        return None
    if not perfiles_dir.is_dir():
        return None
    clave_autor = _clave(autor)
    if not clave_autor:
        return None

    candidatos: List[str] = []
    for ruta in sorted(perfiles_dir.glob("*.md")):
        try:
            contenido = ruta.read_text(encoding="utf-8")
        except OSError:
            continue
        perfil = _entidad_y_variantes(contenido)
        if perfil is None:
            continue
        entidad, variantes = perfil
        clave_entidad = _clave(entidad)
        if clave_entidad == clave_autor:
            return entidad
        if any(_clave(variante) == clave_autor for variante in variantes):
            return entidad
        if _es_candidata_por_subcadena(clave_autor, clave_entidad):
            candidatos.append(entidad)

    if len(candidatos) == 1:
        return candidatos[0]
    return None
