"""Read-only MCP server for OpenCurator.

Spec: openspec/changes/add-mcp-server/specs/mcp-layer/spec.md

Every tool is a thin wrapper over ``core.query`` and never raises to the
client: errors are returned as strings starting with ``Error: ``.
"""

from __future__ import annotations

from pathlib import Path

from mcp.server.fastmcp import FastMCP

from core.query import (
    buscar_documentos,
    leer_documento,
    leer_glosario,
    leer_metadatos,
    leer_perfil,
    listar_documentos,
)
from schemas.documento import slugificar

from core.generation.criterion import listar_criterios


def build_server(base: Path) -> FastMCP:
    """Build a FastMCP server exposing read-only query tools for ``base``."""
    mcp = FastMCP(
        "opencurator",
        instructions=(
            "Servidor MCP de solo lectura para consultar una base de "
            "conocimiento OpenCurator (documentos, glosario y perfiles)."
        ),
    )

    @mcp.tool()
    def list_documents(tipo: str | None = None) -> str:
        """Lista documentos del proyecto. Argumento opcional: tipo (p. ej. fuente, glosario, perfil)."""
        try:
            docs = listar_documentos(base, tipo=tipo)
            return "\n".join(
                f"- {d.id} | {d.titulo} | {d.tipo} | {d.estado_revision} | {d.ruta_relativa}"
                for d in docs
            ) or "(sin documentos)"
        except Exception as exc:
            return f"Error: {exc}"

    @mcp.tool()
    def read_document(id: str) -> str:
        """Devuelve metadatos y cuerpo completo de un documento. Argumento: id (o nombre de archivo sin extensión)."""
        try:
            meta, cuerpo = leer_documento(base, id)
            return meta.to_frontmatter() + "\n\n" + cuerpo
        except Exception as exc:
            return f"Error: {exc}"

    @mcp.tool()
    def get_document_metadata(id: str) -> str:
        """Devuelve solo el frontmatter validado de un documento. Argumento: id (o nombre de archivo sin extensión)."""
        try:
            meta = leer_metadatos(base, id)
            return meta.to_frontmatter()
        except Exception as exc:
            return f"Error: {exc}"

    @mcp.tool()
    def search_documents(consulta: str, campo: str = "texto") -> str:
        """Busca documentos por texto. Argumentos: consulta; campo = texto|tags|conceptos|autor (por defecto texto, busca en título y cuerpo)."""
        try:
            resultados = buscar_documentos(base, consulta, campo=campo)
            return "\n\n".join(
                f"[{r.id}] {r.titulo}\n{r.snippet}" for r in resultados
            ) or "(sin coincidencias)"
        except Exception as exc:
            return f"Error: {exc}"

    @mcp.tool()
    def get_glossary(termino: str | None = None) -> str:
        """Devuelve una entrada del glosario o el glosario completo. Argumento opcional: termino."""
        try:
            entradas = leer_glosario(base)
            if termino:
                clave = slugificar(termino)
                entradas = [
                    e for e in entradas if e.clave == clave or e.termino == termino
                ]
            if not entradas:
                return f"Error: No existe el término '{termino}' en el glosario."
            return "\n\n".join(
                f"### {e.termino}\n{e.definicion or ''}".strip() for e in entradas
            )
        except Exception as exc:
            return f"Error: {exc}"

    @mcp.tool()
    def get_profile(entidad: str) -> str:
        """Devuelve el perfil Markdown de una entidad. Argumento: entidad (nombre o slug)."""
        try:
            contenido = leer_perfil(base, entidad)
            if contenido is None:
                return f"Error: No existe perfil para '{entidad}'."
            return contenido
        except Exception as exc:
            return f"Error: {exc}"

    @mcp.tool()
    def list_criteria(nivel: str | None = None) -> str:
        """Lista los criterios del curador. Argumento opcional: nivel (preferencia, obligacion, restriccion, excepcion)."""
        try:
            criterios = listar_criterios(base, nivel=nivel)
            return "\n".join(
                f"- {c.id} | {c.titulo} | {c.nivel} | {c.ambito or '-'} | {c.ruta_relativa}"
                for c in criterios
            ) or "(sin criterios)"
        except Exception as exc:
            return f"Error: {exc}"

    return mcp


def run(base: Path) -> None:
    """Run the MCP server over stdio for ``base``."""
    build_server(base).run(transport="stdio")
