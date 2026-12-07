"""Test de pin de versión del extra MCP.

Sin instalar el extra: parsea el requisito declarado en pyproject.toml.
"""

import tomllib
from pathlib import Path

from packaging.requirements import Requirement


def test_extra_mcp_excluye_v2():
    pyproject = Path(__file__).resolve().parents[2] / "pyproject.toml"
    data = tomllib.loads(pyproject.read_text(encoding="utf-8"))

    reqs = data["project"]["optional-dependencies"]["mcp"]
    assert len(reqs) == 1

    req = Requirement(reqs[0])
    assert req.name == "mcp"
    # API v1 (mcp.server.fastmcp.FastMCP) compatible; v2 renombró FastMCP.
    assert "1.2.0" in req.specifier
    assert "1.30.0" in req.specifier
    assert "2.0.0" not in req.specifier
    assert "2.1.0" not in req.specifier
