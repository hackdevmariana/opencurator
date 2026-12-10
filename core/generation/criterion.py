"""Criterion scaffolding: structure and persist curator-authored criteria.

Spec: openspec/changes/2026-12-10-add-criterion-document-type/specs/core-generation/spec.md
Spec: openspec/changes/2026-12-10-add-criterion-document-type/specs/core-query/spec.md

Pure helpers (no Rich/Typer imports, no LLM, no ``config.yaml``). A criterion is
authored by the human; these functions only structure and persist it.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from core.query import leer_metadatos, listar_documentos, rutas_documentos
from schemas.documento import NIVELES_CRITERIO, DocumentoMetadata
from schemas.fuente import FuenteItem

#: Synthetic source that marks a document as authored by the curator (there is
#: no external bibliographic source behind a criterion).
FUENTE_CRITERIO_ID = "criterio-manual"

#: Human-readable heading for each normative level.
NIVEL_TITULOS = {
    "preferencia": "Preferencia",
    "obligacion": "Obligación",
    "restriccion": "Restricción",
    "excepcion": "Excepción",
}


@dataclass(frozen=True)
class ResumenCriterio:
    """A criterion as returned by :func:`listar_criterios`."""

    id: str
    titulo: str
    nivel: str
    ambito: Optional[str]
    ruta_relativa: str


def _validar_nivel(nivel: str) -> None:
    if nivel not in NIVELES_CRITERIO:
        raise ValueError(
            f"Nivel inválido: '{nivel}'. Usa: " + ", ".join(NIVELES_CRITERIO) + "."
        )


def _cuerpo_criterio(nivel: str, descripcion: Optional[str]) -> str:
    lineas = [f"## {NIVEL_TITULOS[nivel]}"]
    if descripcion and descripcion.strip():
        lineas.extend(["", descripcion.strip()])
    lineas.extend(["", "## Motivación", "", "## Alternativas descartadas", ""])
    return "\n".join(lineas)


def renderizar_criterio(
    titulo: str,
    nivel: str,
    ambito: Optional[str] = None,
    descripcion: Optional[str] = None,
) -> str:
    """Render a criterion as Markdown with valid frontmatter (no file I/O)."""
    _validar_nivel(nivel)
    identificador = DocumentoMetadata.generar_id(titulo)
    if not identificador:
        raise ValueError(f"El título no genera un id válido: '{titulo}'.")

    ahora = datetime.now(timezone.utc)
    metadata = DocumentoMetadata(
        id=identificador,
        titulo=titulo,
        tipo="criterio",
        fecha_creacion=ahora,
        fecha_modificacion=ahora,
        fuentes=[FuenteItem(id=FUENTE_CRITERIO_ID, tipo="manual")],
        nivel=nivel,
        ambito=ambito,
        fecha_decision=ahora,
    )
    return metadata.to_markdown(_cuerpo_criterio(nivel, descripcion))


def crear_criterio(
    base: Path,
    titulo: str,
    nivel: str,
    ambito: Optional[str] = None,
    descripcion: Optional[str] = None,
) -> Path:
    """Write a criterion to ``00_inbox/<id>.md`` and return that path.

    Raises ``FileNotFoundError`` (the ``oc init`` message) without a project and
    ``ValueError`` when the id already exists (by file stem or stored id),
    without writing anything in the latter case.
    """
    _validar_nivel(nivel)
    identificador = DocumentoMetadata.generar_id(titulo)
    if not identificador:
        raise ValueError(f"El título no genera un id válido: '{titulo}'.")

    rutas = rutas_documentos(base)
    ids_existentes = {resumen.id for resumen in listar_documentos(base)}
    if identificador in ids_existentes or any(
        ruta.stem == identificador for ruta in rutas
    ):
        raise ValueError(f"Ya existe un documento con el id '{identificador}'.")

    contenido = renderizar_criterio(
        titulo, nivel, ambito=ambito, descripcion=descripcion
    )
    destino = base / "00_inbox" / f"{identificador}.md"
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(contenido, encoding="utf-8")
    return destino


def listar_criterios(
    base: Path, nivel: Optional[str] = None
) -> list[ResumenCriterio]:
    """Criterion summaries in document order, optionally filtered by level."""
    resumenes = listar_documentos(base, tipo="criterio")
    criterios: list[ResumenCriterio] = []
    for resumen in resumenes:
        metadata = leer_metadatos(base, resumen.id)
        if nivel is not None and metadata.nivel != nivel:
            continue
        criterios.append(
            ResumenCriterio(
                id=resumen.id,
                titulo=resumen.titulo,
                nivel=metadata.nivel,
                ambito=metadata.ambito,
                ruta_relativa=resumen.ruta_relativa,
            )
        )
    return criterios
