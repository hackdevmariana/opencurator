"""Guard-rail: dependencias runtime declaradas e importables.

Falla si alguien quita una dependencia del pyproject.toml o si falta en el
entorno. No es un test de integración de funciones.
"""

import importlib.util
import tomllib
from pathlib import Path

from packaging.requirements import Requirement

# Distribución (pyproject) → módulo importable (pyyaml expone `yaml`)
DEPENDENCIAS = {
    "typer": "typer",
    "rich": "rich",
    "pydantic": "pydantic",
    "pyyaml": "yaml",
    "httpx": "httpx",
    "markitdown": "markitdown",
    "trafilatura": "trafilatura",
    "urllib3": "urllib3",
}


def _declaradas() -> set[str]:
    pyproject = Path(__file__).resolve().parents[1] / "pyproject.toml"
    datos = tomllib.loads(pyproject.read_text(encoding="utf-8"))
    return {
        Requirement(r).name.lower().replace("_", "-").replace(".", "-")
        for r in datos["project"]["dependencies"]
    }


def test_dependencias_runtime_declaradas_e_importables():
    # 1) Declaradas en pyproject (falla si alguien quita una)
    assert set(DEPENDENCIAS) <= _declaradas()

    # 2) Presentes en el entorno
    for distribucion, modulo in DEPENDENCIAS.items():
        assert importlib.util.find_spec(modulo) is not None, distribucion

    # 3) Módulos clave de la CLI y del core importan completos
    import cli.main  # noqa: F401
    import core.query  # noqa: F401
