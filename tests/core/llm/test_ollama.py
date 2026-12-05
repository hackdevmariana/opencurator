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
    assert capturado["payload"] == {
        "model": "qwen3",
        "prompt": "hola",
        "stream": False,
        "format": "json",
    }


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


def _app_config(proveedor="ollama", modelo="qwen2.5:7b", base_url="http://localhost:11434"):
    from cli.config import AppConfig

    return AppConfig.model_validate(
        {
            "version": "1.0",
            "llm": {
                "default_provider": proveedor,
                "providers": {proveedor: {"model": modelo, "base_url": base_url}},
            },
        }
    )


def test_crear_llm_builds_ollama_from_nested_config():
    from cli.llm import crear_llm

    provider = crear_llm(_app_config())

    assert isinstance(provider, OllamaProvider)
    assert provider.base_url == "http://localhost:11434"
    assert provider.model == "qwen2.5:7b"


def test_crear_llm_unsupported_provider_mentions_setup():
    from cli.llm import crear_llm

    config = _app_config(
        proveedor="openrouter",
        modelo="gpt-4o-mini",
        base_url="https://openrouter.ai/api/v1",
    )
    with pytest.raises(ValueError, match="oc setup"):
        crear_llm(config)


def test_crear_llm_ollama_without_base_url_mentions_setup():
    from cli.llm import crear_llm
    from cli.config import AppConfig

    config = AppConfig.model_validate(
        {
            "version": "1.0",
            "llm": {
                "default_provider": "ollama",
                "providers": {"ollama": {"model": "qwen2.5:7b"}},
            },
        }
    )
    with pytest.raises(ValueError, match="oc setup"):
        crear_llm(config)
