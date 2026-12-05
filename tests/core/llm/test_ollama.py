"""Tests for the Ollama provider and the provider factory.

Spec: openspec/changes/add-cli-layer/specs/llm-providers/spec.md
"""

import json

import httpx
import pytest

from core.llm.ollama import OllamaProvider


def _cliente(handler) -> httpx.Client:
    return httpx.Client(transport=httpx.MockTransport(handler))


def _provider(handler) -> OllamaProvider:
    return OllamaProvider(
        base_url="http://localhost:11434",
        model="qwen3",
        client=_cliente(handler),
    )


# --- OllamaProvider ---------------------------------------------------------


def test_generar_returns_response_field_and_sends_expected_payload():
    capturado = {}

    def handler(request: httpx.Request) -> httpx.Response:
        capturado["url"] = str(request.url)
        capturado["payload"] = json.loads(request.content)
        return httpx.Response(200, json={"response": "texto generado"})

    assert _provider(handler).generar("hola") == "texto generado"
    assert capturado["url"] == "http://localhost:11434/api/generate"
    assert capturado["payload"] == {"model": "qwen3", "prompt": "hola", "stream": False}


def test_generar_connection_error_raises_value_error():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("sin conexión", request=request)

    with pytest.raises(ValueError):
        _provider(handler).generar("hola")


def test_generar_payload_without_response_raises_value_error():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"modelo": "qwen3"})

    with pytest.raises(ValueError):
        _provider(handler).generar("hola")


def test_generar_http_error_status_raises_value_error():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500, json={"error": "boom"})

    with pytest.raises(ValueError):
        _provider(handler).generar("hola")


# --- Factory ----------------------------------------------------------------


def test_crear_llm_builds_ollama_from_config():
    from cli.llm import crear_llm

    provider = crear_llm(
        {
            "llm": {
                "provider": "ollama",
                "base_url": "http://localhost:11434",
                "model": "qwen3",
            }
        }
    )

    assert isinstance(provider, OllamaProvider)
    assert provider.base_url == "http://localhost:11434"
    assert provider.model == "qwen3"


def test_crear_llm_rejects_unknown_provider():
    from cli.llm import crear_llm

    with pytest.raises(ValueError):
        crear_llm({"llm": {"provider": "inexistente"}})
