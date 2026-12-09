"""Pure rendering and export of the document vault for Obsidian.

Spec: openspec/changes/2026-12-09-add-export-obsidian/specs/core-export/spec.md

The module is a presentation layer: it reads the valid documents and writes a
navigable copy, but never modifies anything under ``00_inbox/`` or ``10_docs/``.
``renderizar_documento_obsidian`` performs no I/O; only ``exportar_obsidian``
touches the filesystem.
"""

from pathlib import Path

import yaml

from core.query import (
    leer_documento,
    leer_metadatos,
    listar_documentos,
    rutas_documentos,
)
from schemas.documento import DocumentoMetadata


def _frontmatter_con_aliases(meta: DocumentoMetadata) -> str:
    """Render the frontmatter exactly as ``to_frontmatter`` plus ``aliases``."""
    datos = meta.model_dump(exclude_none=True, mode="json")
    datos_con_aliases: dict = {}
    for clave, valor in datos.items():
        datos_con_aliases[clave] = valor
        if clave == "titulo":
            datos_con_aliases["aliases"] = [meta.titulo]
    return (
        "---\n"
        + yaml.safe_dump(
            datos_con_aliases,
            sort_keys=False,
            allow_unicode=True,
            default_flow_style=False,
        )
        + "---\n"
    )


def _seccion_relaciones(
    meta: DocumentoMetadata, titulos_destino: dict[str, str]
) -> str:
    """Return the appended ``## Relaciones`` section (empty when no relations)."""
    if not meta.relaciones:
        return ""
    lineas = []
    for relacion in meta.relaciones:
        titulo = titulos_destino.get(relacion.destino)
        if titulo:
            enlace = f"[[{relacion.destino}|{titulo}]]"
        else:
            enlace = f"[[{relacion.destino}]]"
        linea = f"- {enlace} — {relacion.tipo}"
        if relacion.nota:
            linea += f" — {relacion.nota}"
        lineas.append(linea)
    return "\n\n## Relaciones\n\n" + "\n".join(lineas)


def renderizar_documento_obsidian(
    meta: DocumentoMetadata,
    cuerpo: str,
    titulos_destino: dict[str, str],
) -> str:
    """Return the Markdown of one exported document (no file I/O)."""
    return (
        _frontmatter_con_aliases(meta)
        + "\n\n"
        + cuerpo
        + _seccion_relaciones(meta, titulos_destino)
    )


def exportar_obsidian(
    base: Path, salida: Path, clean: bool = False
) -> tuple[int, int]:
    """Write ``<salida>/<id>.md`` for every valid document.

    Returns ``(exportados, omitidos)`` where ``omitidos`` counts the Markdown
    files skipped for invalid frontmatter. Raises ``FileNotFoundError`` (the
    ``oc init`` message) when the project has no document directories.
    """
    rutas = rutas_documentos(base)
    validos = listar_documentos(base)
    omitidos = len(rutas) - len(validos)
    if not validos:
        return 0, omitidos

    titulos_destino: dict[str, str] = {}
    for resumen in validos:
        for relacion in leer_metadatos(base, resumen.id).relaciones:
            if relacion.destino in titulos_destino:
                continue
            try:
                titulos_destino[relacion.destino] = leer_metadatos(
                    base, relacion.destino
                ).titulo
            except FileNotFoundError:
                continue

    salida.mkdir(parents=True, exist_ok=True)
    if clean:
        for archivo in salida.glob("*.md"):
            archivo.unlink()

    exportados = 0
    for resumen in validos:
        meta, cuerpo = leer_documento(base, resumen.id)
        texto = renderizar_documento_obsidian(meta, cuerpo, titulos_destino)
        (salida / f"{meta.id}.md").write_text(texto, encoding="utf-8")
        exportados += 1
    return exportados, omitidos
