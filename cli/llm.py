"""LLM provider factory driven by the project configuration.

Spec: openspec/changes/add-cli-layer/specs/llm-providers/spec.md
"""

from typing import Any, Dict

from core.ingestion.llm_provider import LLMProvider
from core.llm.ollama import OllamaProvider


def crear_llm(config: Dict[str, Any]) -> LLMProvider:
    """Build the configured provider or raise ``ValueError`` if unknown."""
    llm_cfg = (config or {}).get("llm") or {}
    proveedor = llm_cfg.get("provider")

    if proveedor == "ollama":
        return OllamaProvider(
            base_url=llm_cfg.get("base_url", "http://localhost:11434"),
            model=llm_cfg.get("model", "qwen3"),
        )

    raise ValueError(f"Provider de LLM desconocido o no configurado: {proveedor!r}")
