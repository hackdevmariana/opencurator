"""Tests for ``mcp_server.server``.

Spec: openspec/changes/add-mcp-server/specs/mcp-layer/spec.md
"""

from pathlib import Path

import pytest

mcp = pytest.importorskip("mcp")
from mcp.shared.memory import create_connected_server_and_client_session  # noqa: E402

from mcp_server.server import build_server  # noqa: E402
from core.generation.criterion import crear_criterio  # noqa: E402
from core.ingestion.assembler import ensamblar_documento  # noqa: E402


def _escribir_doc(directorio: Path, titulo: str, cuerpo: str, doc_id: str) -> None:
    doc = ensamblar_documento(
        cuerpo,
        {
            "titulo": titulo,
            "tags": ["prueba"],
            "conceptos": ["accion"],
            "resumen": "Resumen.",
        },
        {"id": "fuente-origen", "tipo": "pdf", "archivo_original": "origen.pdf"},
    )
    doc.id = doc_id
    (directorio / f"{doc_id}.md").write_text(doc.to_markdown(cuerpo), encoding="utf-8")


@pytest.fixture
def proyecto(tmp_path: Path) -> Path:
    (tmp_path / "00_inbox").mkdir()
    (tmp_path / "10_docs").mkdir()
    (tmp_path / "_meta" / "perfiles").mkdir(parents=True)
    _escribir_doc(
        tmp_path / "00_inbox",
        "Acción humana",
        "La acción humana es intencional.",
        "accion-humana",
    )
    (tmp_path / "_meta" / "perfiles" / "mises.md").write_text(
        "# Mises\n\nPerfil.\n", encoding="utf-8"
    )
    return tmp_path


def test_build_server_registra_siete_herramientas(proyecto: Path):
    server = build_server(proyecto)

    herramientas = {tool.name for tool in server._tool_manager.list_tools()}

    assert herramientas == {
        "list_documents",
        "read_document",
        "get_document_metadata",
        "search_documents",
        "get_glossary",
        "get_profile",
        "list_criteria",
    }


@pytest.mark.anyio
async def test_integracion_list_tools_y_read_document(proyecto: Path):
    server = build_server(proyecto)
    low_level = getattr(server, "_mcp_server", server)

    async with create_connected_server_and_client_session(low_level) as session:
        listado = await session.list_tools()
        nombres = {tool.name for tool in listado.tools}
        assert "read_document" in nombres
        assert len(nombres) == 7

        resultado = await session.call_tool("read_document", {"id": "accion-humana"})

    texto = resultado.content[0].text
    assert "accion-humana" in texto
    assert "La acción humana es intencional." in texto


@pytest.mark.anyio
async def test_search_documents_campo_invalido_devuelve_error(proyecto: Path):
    server = build_server(proyecto)
    low_level = getattr(server, "_mcp_server", server)

    async with create_connected_server_and_client_session(low_level) as session:
        resultado = await session.call_tool(
            "search_documents", {"consulta": "x", "campo": "titulo"}
        )

    texto = resultado.content[0].text
    assert texto.startswith("Error:")
    assert "Campo de búsqueda inválido" in texto


@pytest.mark.anyio
async def test_list_criteria_devuelve_los_criterios(proyecto: Path):
    crear_criterio(proyecto, "Preferencia uno", "preferencia", ambito="personal")
    crear_criterio(proyecto, "Obligación uno", "obligacion")
    server = build_server(proyecto)
    low_level = getattr(server, "_mcp_server", server)

    async with create_connected_server_and_client_session(low_level) as session:
        resultado = await session.call_tool("list_criteria", {})

    texto = resultado.content[0].text
    assert "preferencia-uno" in texto
    assert "obligacion-uno" in texto
    assert "personal" in texto
    assert "00_inbox/preferencia-uno.md" in texto


@pytest.mark.anyio
async def test_list_criteria_filtra_por_nivel(proyecto: Path):
    crear_criterio(proyecto, "Preferencia uno", "preferencia")
    crear_criterio(proyecto, "Obligación uno", "obligacion")
    server = build_server(proyecto)
    low_level = getattr(server, "_mcp_server", server)

    async with create_connected_server_and_client_session(low_level) as session:
        resultado = await session.call_tool(
            "list_criteria", {"nivel": "preferencia"}
        )

    texto = resultado.content[0].text
    assert "preferencia-uno" in texto
    assert "obligacion-uno" not in texto


@pytest.mark.anyio
async def test_list_criteria_sin_criterios(proyecto: Path):
    server = build_server(proyecto)
    low_level = getattr(server, "_mcp_server", server)

    async with create_connected_server_and_client_session(low_level) as session:
        resultado = await session.call_tool("list_criteria", {})

    assert resultado.content[0].text == "(sin criterios)"
