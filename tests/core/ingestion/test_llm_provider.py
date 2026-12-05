"""Tests for the injected LLMProvider protocol.

Spec: openspec/changes/add-ingestion-core/specs/core-ingestion/spec.md
"""

from core.ingestion.llm_provider import LLMProvider


class _FakeLLM:
    def generar(self, prompt: str) -> str:
        return "ok"


class _SinGenerar:
    pass


def test_fake_provider_satisfies_protocol():
    assert isinstance(_FakeLLM(), LLMProvider)


def test_object_without_generar_does_not_satisfy_protocol():
    assert not isinstance(_SinGenerar(), LLMProvider)
