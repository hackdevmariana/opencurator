"""Filename normalisation for ``oc rename``.

Spec: openspec/changes/add-cli-rename/specs/cli-layer/spec.md

Pure helpers (no Rich/Typer imports) so the behaviour can be unit-tested
directly and reused from the CLI layer.
"""

import glob as glob_module
import os
import re
from pathlib import Path
from typing import List, Tuple

# Caracteres que rompen rutas, hashes o frontmatter.
CARACTERES_PELIGROSOS = re.compile(r"""[()\[\]{}\\/#?*:'"<>|]""")

_EXTENSIONES_YAML = (".yaml", ".yml")


def normalizar_nombre(stem: str) -> str:
    """Normalise a file stem: drop dangerous chars, spaces to ``_``, trim ends.

    Accents and letter case are preserved and repeated spaces are not
    collapsed (``"a  b"`` -> ``"a__b"``).
    """
    limpio = CARACTERES_PELIGROSOS.sub("", stem)
    limpio = limpio.replace(" ", "_")
    return limpio.strip("_-")


def _normalizar_archivo(nombre: str) -> str:
    """Apply :func:`normalizar_nombre` to the stem and keep the extension."""
    stem, extension = os.path.splitext(nombre)
    return f"{normalizar_nombre(stem)}{extension}"


def seleccionar_archivos(ruta: Path, all_files: bool = False) -> List[Path]:
    """Return the files ``oc rename`` should consider for ``ruta``.

    A single file is always included (YAML is rejected); a directory yields
    its direct children only, skipping dotfiles and YAML, and non-PDF files
    unless ``all_files`` is set.
    """
    if ruta.is_dir():
        archivos: List[Path] = []
        for candidato in sorted(ruta.iterdir()):
            if not candidato.is_file() or candidato.name.startswith("."):
                continue
            if candidato.suffix.lower() in _EXTENSIONES_YAML:
                continue
            if not all_files and candidato.suffix.lower() != ".pdf":
                continue
            archivos.append(candidato)
        return archivos

    if ruta.suffix.lower() in _EXTENSIONES_YAML:
        raise ValueError(
            f"Los archivos YAML no se renombran ({ruta.name}): "
            "renómbralo manualmente antes de ingerir."
        )
    return [ruta]


def _indice_libre(
    directorio: Path, stem: str, extension: str, reclamados: set[str]
) -> int:
    """Next free numeric suffix for ``{stem}-N{extension}`` in ``directorio``."""
    patron = re.compile(rf"^{re.escape(stem)}-(\d+){re.escape(extension)}$")
    maximo = 0
    busqueda = f"{glob_module.escape(stem)}-*{glob_module.escape(extension)}"
    for existente in directorio.glob(busqueda):
        coincidencia = patron.match(existente.name)
        if coincidencia:
            maximo = max(maximo, int(coincidencia.group(1)))
    for nombre in reclamados:
        coincidencia = patron.match(nombre)
        if coincidencia:
            maximo = max(maximo, int(coincidencia.group(1)))
    return maximo + 1


def planificar(ruta: Path, all_files: bool = False) -> List[Tuple[Path, Path]]:
    """Build the ``(origen, destino)`` renames for ``ruta``.

    Only files whose name changes are returned. Collisions with files that
    stay put (already-clean files in the batch or files not being renamed) are
    resolved with a numeric suffix (``fichero-1.pdf``, ``fichero-2.pdf``, ...),
    so an existing file is never overwritten.
    """
    archivos = seleccionar_archivos(ruta, all_files)
    directorio = ruta if ruta.is_dir() else ruta.parent

    en_disco = {p.name for p in directorio.iterdir() if p.is_file()}
    vaciados = {
        archivo.name
        for archivo in archivos
        if _normalizar_archivo(archivo.name) not in ("", archivo.name)
    }
    stay = en_disco - vaciados

    reclamados: set[str] = set()
    cambios: List[Tuple[Path, Path]] = []
    for archivo in sorted(archivos, key=lambda p: p.name):
        esperado = _normalizar_archivo(archivo.name)
        if not esperado or esperado == archivo.name:
            continue

        candidato = esperado
        if candidato in stay or candidato in reclamados:
            stem, extension = os.path.splitext(esperado)
            while True:
                numero = _indice_libre(directorio, stem, extension, reclamados)
                candidato = f"{stem}-{numero}{extension}"
                if candidato not in stay and candidato not in reclamados:
                    break

        reclamados.add(candidato)
        cambios.append((archivo, directorio / candidato))
    return cambios
