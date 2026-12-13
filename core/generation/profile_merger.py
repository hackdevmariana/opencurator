"""Detection and merge of duplicated author profiles in ``_meta/perfiles``.

Spec: openspec/changes/2026-12-13-add-merge-profiles-command/specs/core-generation/spec.md
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Sequence, Tuple

import yaml

from core.generation.profile import mergear_variantes
from core.names import normalizar_autor
from schemas.documento import slugificar

SECCION_REFERENCIAS = "## Referencias"


class _CargadorPerfil(yaml.SafeLoader):
    """SafeLoader that keeps ISO timestamps (``generado``) as plain strings."""


# Solo afecta a la subclase: los resolvers del SafeLoader no se mutan.
_CargadorPerfil.yaml_implicit_resolvers = {
    inicial: [
        (etiqueta, patron)
        for etiqueta, patron in resolvers
        if etiqueta != "tag:yaml.org,2002:timestamp"
    ]
    for inicial, resolvers in yaml.SafeLoader.yaml_implicit_resolvers.items()
}


@dataclass(frozen=True)
class GrupoFusion:
    """Duplicate group: one primary profile plus the secondaries to merge."""

    primaria: Path
    secundarias: Tuple[Path, ...]


@dataclass(frozen=True)
class PerfilFusionado:
    """Merged profile content ready to be written by the CLI."""

    primaria: Path
    secundarias: Tuple[Path, ...]
    contenido: str


@dataclass(frozen=True)
class _Perfil:
    ruta: Path
    entidad: str
    variantes: Tuple[str, ...]
    obras: Tuple[Dict[str, str], ...]
    frontmatter: Dict[str, Any]
    cuerpo: str


def _partir(texto: str) -> Tuple[Dict[str, Any], str]:
    """Split a profile into its frontmatter mapping and Markdown body."""
    lineas = texto.splitlines(keepends=True)
    if not lineas or lineas[0].strip() != "---":
        raise ValueError("el archivo no empieza con frontmatter")
    cierre = next(
        (indice for indice, linea in enumerate(lineas[1:], start=1) if linea.strip() == "---"),
        None,
    )
    if cierre is None:
        raise ValueError("el frontmatter no está cerrado")
    datos = yaml.load("".join(lineas[1:cierre]), Loader=_CargadorPerfil) or {}
    if not isinstance(datos, dict):
        raise ValueError("el frontmatter no es un mapa YAML")
    cuerpo = "".join(lineas[cierre + 1 :])
    if cuerpo.startswith("\n"):
        cuerpo = cuerpo[1:]
    return datos, cuerpo


def _obras_legibles(crudas: Any) -> Tuple[Dict[str, str], ...]:
    if crudas is None:
        return ()
    if not isinstance(crudas, list):
        raise ValueError("'obras' debe ser una lista")
    obras: List[Dict[str, str]] = []
    for obra in crudas:
        if isinstance(obra, dict):
            titulo = str(obra.get("titulo") or "").strip()
            origen = str(obra.get("origen") or "ia")
        elif isinstance(obra, str):
            titulo, origen = obra.strip(), "ia"
        else:
            continue
        if titulo:
            obras.append({"titulo": titulo, "origen": origen})
    return tuple(obras)


def _leer_perfil(ruta: Path) -> _Perfil:
    datos, cuerpo = _partir(ruta.read_text(encoding="utf-8"))
    entidad = datos.get("entidad")
    if not isinstance(entidad, str) or not entidad.strip():
        raise ValueError(f"el perfil '{ruta.name}' no declara 'entidad'")
    variantes_crudas = datos.get("variantes") or []
    if not isinstance(variantes_crudas, list):
        raise ValueError("'variantes' debe ser una lista")
    variantes = tuple(
        variante.strip()
        for variante in variantes_crudas
        if isinstance(variante, str) and variante.strip()
    )
    return _Perfil(
        ruta=ruta,
        entidad=entidad.strip(),
        variantes=variantes,
        obras=_obras_legibles(datos.get("obras")),
        frontmatter=datos,
        cuerpo=cuerpo,
    )


def _nombres(perfil: _Perfil) -> set[str]:
    """Normalized entity plus normalized variants (empty forms dropped)."""
    nombres = {normalizar_autor(perfil.entidad)}
    nombres.update(normalizar_autor(variante) for variante in perfil.variantes)
    return {nombre for nombre in nombres if nombre}


def _elegir_primaria(perfiles: Sequence[_Perfil]) -> _Perfil:
    """Longest slug wins; ties go to the largest body, then the file name."""
    return min(
        perfiles,
        key=lambda perfil: (
            -len(perfil.ruta.stem),
            -len(perfil.cuerpo),
            perfil.ruta.name,
        ),
    )


def detectar_duplicados(
    perfiles_dir: Path,
) -> Tuple[List[GrupoFusion], List[str]]:
    """Return duplicate profile groups and the names of unparseable profiles.

    Reads files but never writes or deletes anything. Duplicates are computed
    from the normalized entity and variants (``normalizar_autor``), following
    the spec of this change.
    """
    rutas = (
        sorted(perfiles_dir.glob("*.md"), key=lambda ruta: ruta.name)
        if perfiles_dir.is_dir()
        else []
    )
    omitidos: List[str] = []
    legibles: List[_Perfil] = []
    for ruta in rutas:
        try:
            legibles.append(_leer_perfil(ruta))
        except (OSError, ValueError, yaml.YAMLError):
            omitidos.append(ruta.name)

    entidades = [normalizar_autor(perfil.entidad) for perfil in legibles]
    nombres = [_nombres(perfil) for perfil in legibles]

    padre = list(range(len(legibles)))

    def _raiz(indice: int) -> int:
        while padre[indice] != indice:
            padre[indice] = padre[padre[indice]]
            indice = padre[indice]
        return indice

    def _unir(uno: int, otro: int) -> None:
        raiz_uno = _raiz(uno)
        raiz_otro = _raiz(otro)
        if raiz_uno != raiz_otro:
            padre[raiz_otro] = raiz_uno

    for indice in range(len(legibles)):
        for indice_b in range(indice + 1, len(legibles)):
            coincide = (
                bool(entidades[indice]) and entidades[indice] in nombres[indice_b]
            ) or (
                bool(entidades[indice_b]) and entidades[indice_b] in nombres[indice]
            )
            if coincide:
                _unir(indice, indice_b)

    componentes: Dict[int, List[int]] = {}
    for indice in range(len(legibles)):
        componentes.setdefault(_raiz(indice), []).append(indice)

    grupos: List[GrupoFusion] = []
    for indices in componentes.values():
        if len(indices) < 2:
            continue
        miembros = [legibles[indice] for indice in indices]
        primaria = _elegir_primaria(miembros)
        secundarias = tuple(
            sorted(
                (perfil.ruta for perfil in miembros if perfil.ruta != primaria.ruta),
                key=lambda ruta: ruta.name,
            )
        )
        grupos.append(GrupoFusion(primaria=primaria.ruta, secundarias=secundarias))

    grupos.sort(key=lambda grupo: grupo.primaria.name)
    return grupos, omitidos


def _referencias(cuerpo: str) -> List[str]:
    """Reference lines (trimmed, non-empty) after the ``## Referencias`` heading."""
    marca = cuerpo.find(SECCION_REFERENCIAS)
    if marca == -1:
        return []
    resto = cuerpo[marca + len(SECCION_REFERENCIAS) :]
    return [linea.strip() for linea in resto.splitlines() if linea.strip()]


def _reemplazar_referencias(cuerpo: str, referencias: List[str]) -> str:
    """Replace the reference list keeping the rest of the body byte for byte."""
    marca = cuerpo.find(SECCION_REFERENCIAS)
    if marca == -1:
        prefijo = cuerpo.rstrip() + "\n\n" if cuerpo.strip() else ""
    else:
        fin = cuerpo.find("\n", marca)
        prefijo = cuerpo if fin == -1 else cuerpo[: fin + 1]
        prefijo += "\n"
    if not referencias:
        return prefijo
    return prefijo + "\n".join(referencias) + "\n"


def fusionar_perfiles(grupo: GrupoFusion) -> PerfilFusionado:
    """Return the merged Markdown of ``grupo`` without writing anything.

    The primary body is preserved (only ``## Referencias`` is extended),
    ``variantes`` are merged with ``mergear_variantes`` and ``obras`` are
    unioned by ``slugificar(titulo)`` keeping the primary entry.
    """
    primaria = _leer_perfil(grupo.primaria)
    secundarias = [_leer_perfil(ruta) for ruta in grupo.secundarias]

    variantes = list(primaria.variantes)
    obras: List[Dict[str, str]] = [dict(obra) for obra in primaria.obras]
    claves_obras = {slugificar(obra["titulo"]) for obra in obras}
    referencias = _referencias(primaria.cuerpo)
    vistos = set(referencias)

    for secundaria in secundarias:
        variantes = mergear_variantes(variantes, list(secundaria.variantes))
        for obra in secundaria.obras:
            clave = slugificar(obra["titulo"])
            if clave and clave not in claves_obras:
                claves_obras.add(clave)
                obras.append(dict(obra))
        for referencia in _referencias(secundaria.cuerpo):
            if referencia in vistos:
                continue
            vistos.add(referencia)
            referencias.append(referencia)

    datos: Dict[str, Any] = dict(primaria.frontmatter)
    datos["entidad"] = primaria.entidad
    datos["obras"] = obras
    if variantes:
        datos["variantes"] = variantes
    else:
        datos.pop("variantes", None)

    frontmatter = yaml.safe_dump(datos, sort_keys=False, allow_unicode=True)
    cuerpo = _reemplazar_referencias(primaria.cuerpo, referencias)
    contenido = f"---\n{frontmatter}---\n\n{cuerpo}".rstrip("\n") + "\n"
    return PerfilFusionado(
        primaria=grupo.primaria,
        secundarias=grupo.secundarias,
        contenido=contenido,
    )
