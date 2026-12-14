"""Enriquecimiento de las referencias de un perfil desde el corpus.

Cuenta menciones de la entidad y sus variantes en los documentos ingeridos y
reconstruye solo la sección ``## Referencias`` del perfil. Todas las funciones
son puras: no escriben ficheros ni llaman al LLM.

Spec: openspec/changes/2026-12-14-add-enrich-profiles-command/specs/core-generation/spec.md
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from os.path import relpath
from pathlib import Path
from typing import Iterable, List, Optional, Pattern, Sequence, Tuple

from core.generation.profile import (
    Mencion,
    _HUECO_AUTOR,
    _campos_metadatos,
    _enlace,
    _leer_cuerpo,
    _normalizar,
)
from core.names import normalizar_autor
from schemas.documento import DocumentoMetadata

_ENCABEZADO_REFERENCIAS = re.compile(r"(?m)^## Referencias[ \t]*$")
_SIGUIENTE_SECCION = re.compile(r"(?m)^## ")
_PATRON_REFERENCIA = re.compile(
    r"^-\s*\[(?P<titulo>[^\]]*)\]\((?P<ruta>[^)]+)\)"
    r"(?:\s*(?:·|\()\s*(?P<conteo>\d+)\s+menci[oó]n(?:es)?\)?)?\s*$"
)


@dataclass(frozen=True)
class ReferenciaContada:
    """Un documento que menciona al autor, con su número de menciones."""

    ruta: Path
    titulo: str
    conteo: int


@dataclass(frozen=True)
class AplicacionReferencias:
    """Resultado de reconstruir la sección de referencias de un perfil."""

    texto: str
    anadidas: int
    actualizadas: int


def _patron_combinado(
    entidad: str, variantes: Iterable[str]
) -> Optional[Pattern[str]]:
    """Un solo patrón con todas las formas, de la más a la menos específica."""
    formas: set[str] = set()
    for nombre in [entidad, *variantes]:
        if not isinstance(nombre, str):
            continue
        normalizado = normalizar_autor(nombre)
        tokens = [
            re.escape(token)
            for token in re.split(r"[\s-]+", normalizado)
            if token
        ]
        if tokens:
            formas.add(_HUECO_AUTOR.join(tokens))
    if not formas:
        return None
    alternativas = sorted(formas, key=len, reverse=True)
    return re.compile(r"(?<!\w)(?:" + "|".join(alternativas) + r")(?!\w)")


def contar_referencias(
    entidad: str,
    variantes: Iterable[str],
    documentos: Sequence[Tuple[DocumentoMetadata, Path]],
) -> List[ReferenciaContada]:
    """Cuenta menciones de ``entidad`` y sus ``variantes`` por documento.

    Usa un único patrón combinado, de modo que un fragmento cubierto por dos
    nombres se cuenta una sola vez. Cuenta los campos de frontmatter que define
    ``_campos_metadatos`` más el cuerpo, sin tildes ni mayúsculas y con límites
    de palabra. Devuelve solo los documentos con al menos una mención, ordenados
    por conteo desc, título asc y ruta.
    """
    patron = _patron_combinado(entidad, variantes)
    if patron is None:
        return []

    referencias: List[ReferenciaContada] = []
    for doc, ruta in documentos:
        conteo = sum(
            len(patron.findall(_normalizar(campo)))
            for campo in _campos_metadatos(doc)
        )
        conteo += len(patron.findall(_normalizar(_leer_cuerpo(Path(ruta)))))
        if conteo == 0:
            continue
        referencias.append(
            ReferenciaContada(
                ruta=Path(ruta), titulo=doc.titulo, conteo=conteo
            )
        )
    return sorted(
        referencias,
        key=lambda referencia: (
            -referencia.conteo,
            referencia.titulo,
            str(referencia.ruta),
        ),
    )


def _partir_seccion(
    cuerpo: str,
) -> Tuple[str, List[str], str, bool]:
    """Divide ``cuerpo`` en (prefijo, líneas, sección siguiente, encabezado)."""
    encabezado = _ENCABEZADO_REFERENCIAS.search(cuerpo)
    if encabezado is None:
        return cuerpo.rstrip(), [], "", False
    fin_encabezado = cuerpo.find("\n", encabezado.end())
    if fin_encabezado == -1:
        return cuerpo + "\n", [], "", True
    prefijo = cuerpo[: fin_encabezado + 1]
    resto = cuerpo[fin_encabezado + 1 :]
    siguiente = _SIGUIENTE_SECCION.search(resto)
    if siguiente is None:
        contenidos, cola = resto, ""
    else:
        contenidos, cola = resto[: siguiente.start()], resto[siguiente.start() :]
    lineas = [linea.strip() for linea in contenidos.splitlines() if linea.strip()]
    return prefijo, lineas, cola, True


def _reconstruir(
    prefijo: str, lineas: List[str], cola: str, tiene_encabezado: bool
) -> str:
    """Recompone la sección conservando el resto del cuerpo."""
    resultado = prefijo
    if tiene_encabezado:
        resultado += "\n"
    elif lineas or cola:
        if resultado:
            resultado += "\n\n## Referencias\n\n"
        else:
            resultado = "## Referencias\n\n"
    if lineas:
        resultado += "\n".join(lineas) + "\n"
    if cola:
        if not resultado.endswith("\n\n"):
            resultado += "\n"
        resultado += cola
    return resultado


def _clave(ruta: Path, base: Path) -> str:
    """Ruta relativa del enlace tal como se escribe en el perfil."""
    return Path(relpath(Path(ruta), start=base)).as_posix()


def _formatear(referencia: ReferenciaContada, base: Path) -> str:
    return _enlace(
        Mencion(
            titulo=referencia.titulo,
            ruta=referencia.ruta,
            conteo=referencia.conteo,
        ),
        base,
    )


def aplicar_referencias(
    texto: str, referencias: Sequence[ReferenciaContada], base: Path
) -> str:
    """Devuelve el perfil con solo ``## Referencias`` reconstruida.

    ``base`` es el directorio de perfiles desde el que se calculan los enlaces
    relativos. Nunca escribe nada.
    """
    return aplicar_referencias_con_cambios(texto, referencias, base).texto


def aplicar_referencias_con_cambios(
    texto: str, referencias: Sequence[ReferenciaContada], base: Path
) -> AplicacionReferencias:
    """Como :func:`aplicar_referencias` pero informa de los cambios.

    Las referencias existentes se localizan por su ruta relativa: su contador y
    su línea se refrescan (sin duplicar) y, si hoy no tienen menciones, se
    conservan con el contador anterior. Las líneas que no son enlaces se
    preservan literalmente al final. El frontmatter y el resto del cuerpo se
    mantienen byte a byte.
    """
    partes = texto.split("---", 2)
    if len(partes) < 3:
        raise ValueError("El perfil no tiene frontmatter (---)")
    cabecera, cuerpo = partes[1], partes[2]
    prefijo, existentes, cola, tiene_encabezado = _partir_seccion(cuerpo)

    orden_previo: dict[str, int] = {}
    previas: dict[str, Tuple[str, int, str]] = {}
    no_parseables: List[str] = []
    for linea in existentes:
        coincidencia = _PATRON_REFERENCIA.match(linea)
        if coincidencia is None:
            no_parseables.append(linea)
            continue
        clave = coincidencia.group("ruta")
        orden_previo[clave] = len(orden_previo)
        previas[clave] = (
            linea,
            int(coincidencia.group("conteo") or 0),
            coincidencia.group("titulo"),
        )

    entradas: List[Tuple[int, str, str, str, bool]] = []
    claves_actuales: set[str] = set()
    anadidas = 0
    for referencia in referencias:
        clave = _clave(referencia.ruta, base)
        if clave in claves_actuales:
            continue
        claves_actuales.add(clave)
        linea = _formatear(referencia, base)
        existente = clave in previas
        if not existente:
            anadidas += 1
        entradas.append(
            (referencia.conteo, referencia.titulo, clave, linea, existente)
        )
    for clave, (linea, conteo, titulo) in previas.items():
        if clave in claves_actuales:
            continue
        entradas.append((conteo, titulo, clave, linea, True))

    entradas.sort(
        key=lambda entrada: (-entrada[0], entrada[1], entrada[2])
    )

    actualizadas = 0
    for indice, entrada in enumerate(entradas):
        _, _, clave, linea, existente = entrada
        if not existente:
            continue
        linea_previa = previas[clave][0]
        if linea != linea_previa or indice != orden_previo[clave]:
            actualizadas += 1

    finales = [entrada[3] for entrada in entradas] + no_parseables
    nuevo_cuerpo = _reconstruir(prefijo, finales, cola, tiene_encabezado)
    return AplicacionReferencias(
        texto=f"{partes[0]}---{cabecera}---{nuevo_cuerpo}",
        anadidas=anadidas,
        actualizadas=actualizadas,
    )
