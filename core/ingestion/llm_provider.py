"""LLM provider protocol for the ingestion core.

Spec: openspec/changes/add-ingestion-core/specs/core-ingestion/spec.md
"""

from typing import Protocol, runtime_checkable


@runtime_checkable
class LLMProvider(Protocol):
    """Minimal LLM interface: turn a prompt into a raw string completion."""

    def generar(self, prompt: str) -> str:
        """Return the model's raw response for ``prompt``."""
        ...
