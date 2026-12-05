"""LLM provider factory driven by the project configuration.

Spec: openspec/changes/add-cli-setup/specs/llm-providers/spec.md
"""

from core.ingestion.llm_provider import LLMProvider
from core.llm.ollama import OllamaProvider

from .config import AppConfig


def crear_llm(config: AppConfig) -> LLMProvider:
    """Build the configured provider or raise an actionable ``ValueError``."""
    proveedor = config.llm.default_provider
    cfg = config.llm.providers[proveedor]  # validated: exists and is enabled

    if proveedor == "ollama":
        if not cfg.base_url:
            raise ValueError(
                "El provider 'ollama' necesita 'base_url' en config.yaml. "
                "Ejecuta 'oc setup' para reconfigurarlo."
            )
        return OllamaProvider(base_url=cfg.base_url, model=cfg.model)

    raise ValueError(
        f"El provider '{proveedor}' aún no está soportado por OpenCurator. "
        "Ejecuta 'oc setup' y elige Ollama."
    )
