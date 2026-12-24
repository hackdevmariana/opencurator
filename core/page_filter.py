"""Filtro determinista por número de páginas para triage.

Spec: openspec/changes/2026-12-22-add-triage-page-filter/specs/core-page-filter/spec.md
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from pypdf import PdfReader

DECISION_ACEPTADO = "aceptado"
DECISION_DEMASIADO_CORTO = "rechazado_demasiado_corto"
DECISION_DEMASIADO_LARGO = "rechazado_demasiado_largo"
DECISION_DESCONOCIDO = "desconocido"

MOTIVO_DEMASIADO_CORTO = "rechazado_demasiado_corto"
MOTIVO_DEMASIADO_LARGO = "rechazado_demasiado_largo"


@dataclass(frozen=True)
class ResultadoFiltroPaginas:
    """Resultado determinista de evaluar el filtro de páginas."""

    ruta: Path
    paginas: Optional[int]
    decision: str
    motivo: Optional[str]
    filtro_activo: bool


def validar_limites_paginas(
    min_pages: Optional[int], max_pages: Optional[int]
) -> None:
    """Valida límites de páginas.

    Lanza ``ValueError`` si algún límite es negativo o si ``min_pages`` es
    mayor que ``max_pages``.
    """
    for nombre, valor in (("min_pages", min_pages), ("max_pages", max_pages)):
        if valor is None:
            continue
        if not isinstance(valor, int) or isinstance(valor, bool):
            raise ValueError(f"'{nombre}' debe ser un entero >= 0.")
        if valor < 0:
            raise ValueError(f"'{nombre}' debe ser >= 0.")
    if min_pages is not None and max_pages is not None and min_pages > max_pages:
        raise ValueError(
            "'--min-pages' no puede ser mayor que '--max-pages'."
        )


def contar_paginas(ruta: Path) -> Optional[int]:
    """Devuelve el número de páginas de un PDF, o ``None`` si es desconocido.

    Solo PDFs legibles producen un recuento conocido (incluido 0). PDFs
    cifrados/corruptos/ilegibles y archivos no PDF devuelven ``None``.
    Nunca invoca LLM ni escribe archivos.
    """
    if ruta.suffix.lower() != ".pdf":
        return None
    try:
        with ruta.open("rb") as archivo:
            lector = PdfReader(archivo)
            return len(lector.pages)
    except Exception:
        return None


def evaluar_filtro_paginas(
    ruta: Path,
    min_pages: Optional[int] = None,
    max_pages: Optional[int] = None,
) -> ResultadoFiltroPaginas:
    """Evalúa un archivo contra límites de páginas.

    Cuando no hay límites (filtro inactivo), no inspecciona el archivo.
    """
    validar_limites_paginas(min_pages, max_pages)
    filtro_activo = min_pages is not None or max_pages is not None
    if not filtro_activo:
        return ResultadoFiltroPaginas(
            ruta=ruta,
            paginas=None,
            decision=DECISION_ACEPTADO,
            motivo=None,
            filtro_activo=False,
        )

    paginas = contar_paginas(ruta)
    if paginas is None:
        return ResultadoFiltroPaginas(
            ruta=ruta,
            paginas=None,
            decision=DECISION_DESCONOCIDO,
            motivo=None,
            filtro_activo=True,
        )

    if min_pages is not None and paginas < min_pages:
        return ResultadoFiltroPaginas(
            ruta=ruta,
            paginas=paginas,
            decision=DECISION_DEMASIADO_CORTO,
            motivo=MOTIVO_DEMASIADO_CORTO,
            filtro_activo=True,
        )
    if max_pages is not None and paginas > max_pages:
        return ResultadoFiltroPaginas(
            ruta=ruta,
            paginas=paginas,
            decision=DECISION_DEMASIADO_LARGO,
            motivo=MOTIVO_DEMASIADO_LARGO,
            filtro_activo=True,
        )

    return ResultadoFiltroPaginas(
        ruta=ruta,
        paginas=paginas,
        decision=DECISION_ACEPTADO,
        motivo=None,
        filtro_activo=True,
    )
