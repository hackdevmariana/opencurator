"""Project configuration I/O for the CLI.

Spec: openspec/changes/add-cli-layer/specs/cli-layer/spec.md
"""

from pathlib import Path
from typing import Any, Dict

import yaml

CONFIG_FILENAME = "config.yaml"

CONFIG_BASICO = """version: "1.0"
llm:
  provider: ollama
  base_url: http://localhost:11434
  model: qwen3
"""


def crear_config(ruta: str) -> Path:
    """Write the default ``config.yaml`` under ``ruta`` and return its path."""
    destino = Path(ruta) / CONFIG_FILENAME
    destino.write_text(CONFIG_BASICO, encoding="utf-8")
    return destino


def load_config(ruta: str = ".") -> Dict[str, Any]:
    """Load ``config.yaml`` from ``ruta``; raise ``FileNotFoundError`` if absent."""
    archivo = Path(ruta) / CONFIG_FILENAME
    if not archivo.is_file():
        raise FileNotFoundError(
            f"No se encontró '{CONFIG_FILENAME}' en '{Path(ruta).resolve()}'. "
            "Ejecuta 'oc init' primero."
        )

    datos = yaml.safe_load(archivo.read_text(encoding="utf-8"))
    if datos is None:
        return {}
    if not isinstance(datos, dict):
        raise ValueError(f"'{CONFIG_FILENAME}' debe contener un objeto YAML")
    return datos
