"""Detection of duplicated PDFs by content similarity.

Spec: openspec/changes/2026-12-13-add-dedup-command/specs/core-ingestion/spec.md
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from difflib import SequenceMatcher
from itertools import combinations
from pathlib import Path

from core.ingestion.converters import convertir_pdf

UMBRAL_POR_DEFECTO = 85.0


@dataclass(frozen=True)
class ParDuplicado:
    """Pair of PDFs whose similarity reached the threshold."""

    ruta_a: Path
    ruta_b: Path
    similitud: float  # porcentaje, 0-100


@dataclass(frozen=True)
class GrupoDuplicados:
    """Deterministic duplicate group with the pairs that justify it."""

    rutas: tuple[Path, ...]
    pares: tuple[ParDuplicado, ...]


class _UnionFind:
    """Minimal union-find to build connected components deterministically."""

    def __init__(self, total: int) -> None:
        self._padre = list(range(total))

    def encontrar(self, indice: int) -> int:
        while self._padre[indice] != indice:
            self._padre[indice] = self._padre[self._padre[indice]]
            indice = self._padre[indice]
        return indice

    def unir(self, uno: int, otro: int) -> None:
        raiz_uno = self.encontrar(uno)
        raiz_otro = self.encontrar(otro)
        if raiz_uno != raiz_otro:
            self._padre[raiz_otro] = raiz_uno


def _archivos_pdf(directorio: Path) -> list[Path]:
    """Expand ``*.pdf`` in deterministic (alphabetical) order."""
    return sorted(
        (ruta for ruta in directorio.glob("*.pdf") if ruta.is_file()),
        key=lambda ruta: ruta.name,
    )


def _hash_sha256(ruta: Path) -> str:
    """Return the SHA-256 hex digest of a file, read in 1 MiB blocks."""
    digest = hashlib.sha256()
    with ruta.open("rb") as manejador:
        for bloque in iter(lambda: manejador.read(1 << 20), b""):
            digest.update(bloque)
    return digest.hexdigest()


def _similitud(texto_a: str, texto_b: str) -> float:
    """Return the similarity percentage between two texts.

    ``autojunk`` is disabled: the heuristic drops frequent elements and
    distorts long book texts.
    """
    return SequenceMatcher(None, texto_a, texto_b, autojunk=False).ratio() * 100.0


def detectar_duplicados(
    directorio: Path, umbral: float
) -> tuple[list[GrupoDuplicados], list[str]]:
    """Group the PDFs under ``directorio`` whose content similarity reaches ``umbral``.

    Reads files but never writes or deletes anything. Byte-identical files are
    grouped at 100% without extracting their text; only the representative of
    each distinct hash is extracted with ``convertir_pdf`` and compared
    pairwise. Files that cannot be read are skipped and returned by name.
    """
    archivos = _archivos_pdf(directorio)
    omitidos: list[str] = []

    por_hash: dict[str, list[Path]] = {}
    for ruta in archivos:
        try:
            hash_archivo = _hash_sha256(ruta)
        except OSError:
            omitidos.append(ruta.name)
            continue
        por_hash.setdefault(hash_archivo, []).append(ruta)

    grupos: list[GrupoDuplicados] = []
    for rutas_hash in por_hash.values():
        if len(rutas_hash) < 2:
            continue
        pares = tuple(
            ParDuplicado(ruta_a=uno, ruta_b=otro, similitud=100.0)
            for uno, otro in combinations(rutas_hash, 2)
        )
        grupos.append(GrupoDuplicados(rutas=tuple(rutas_hash), pares=pares))

    # Solo un representante por hash distinto pasa por extracción de texto;
    # los archivos ya agrupados por hash idéntico no necesitan compararse.
    representantes = sorted(
        (
            rutas_hash[0]
            for rutas_hash in por_hash.values()
            if len(rutas_hash) == 1
        ),
        key=lambda ruta: ruta.name,
    )
    textos: dict[Path, str] = {}
    for ruta in representantes:
        try:
            cuerpo, _ = convertir_pdf(ruta)
        except (OSError, ValueError):
            omitidos.append(ruta.name)
            continue
        textos[ruta] = cuerpo

    comparables = sorted(textos, key=lambda ruta: ruta.name)
    uniones = _UnionFind(len(comparables))
    pares_similares: list[ParDuplicado] = []
    for indice, ruta_a in enumerate(comparables):
        for indice_b in range(indice + 1, len(comparables)):
            ruta_b = comparables[indice_b]
            similitud = _similitud(textos[ruta_a], textos[ruta_b])
            if similitud >= umbral:
                uniones.unir(indice, indice_b)
                pares_similares.append(
                    ParDuplicado(ruta_a=ruta_a, ruta_b=ruta_b, similitud=similitud)
                )

    componentes: dict[int, list[int]] = {}
    for indice in range(len(comparables)):
        componentes.setdefault(uniones.encontrar(indice), []).append(indice)

    for indices in componentes.values():
        if len(indices) < 2:
            continue
        miembros = sorted(
            (comparables[indice] for indice in indices), key=lambda ruta: ruta.name
        )
        pares_grupo = tuple(
            par
            for par in pares_similares
            if par.ruta_a in miembros and par.ruta_b in miembros
        )
        grupos.append(GrupoDuplicados(rutas=tuple(miembros), pares=pares_grupo))

    grupos.sort(key=lambda grupo: grupo.rutas[0].name)
    return grupos, omitidos


def elegir_conservado(grupo: list[Path]) -> Path:
    """Return the file to keep from a duplicate group.

    The stem containing ``__`` wins when exactly one does (``Autor__Titulo.pdf``
    convention); otherwise the alphabetically first path is kept, so the result
    is always deterministic.
    """
    ordenados = sorted(grupo, key=lambda ruta: ruta.name)
    if not ordenados:
        raise ValueError("El grupo de duplicados está vacío.")
    con_separador = [ruta for ruta in ordenados if "__" in ruta.stem]
    if len(con_separador) == 1:
        return con_separador[0]
    return ordenados[0]
