"""Tests for config.yaml models and loading.

Spec: openspec/changes/add-cli-setup/specs/cli-layer/spec.md
"""

from pathlib import Path

import pytest

from cli.config import AppConfig, crear_config, load_config

YAML_ANIDADO = """version: "1.0"
llm:
  default_provider: ollama
  providers:
    ollama:
      enabled: true
      model: qwen2.5:7b
      base_url: http://localhost:11434
"""


def _escribir(tmp_path: Path, texto: str = YAML_ANIDADO) -> Path:
    (tmp_path / "config.yaml").write_text(texto, encoding="utf-8")
    return tmp_path


def test_load_config_parses_nested_yaml(tmp_path):
    config = load_config(str(_escribir(tmp_path)))

    assert isinstance(config, AppConfig)
    assert config.version == "1.0"
    assert config.llm.default_provider == "ollama"
    assert config.llm.providers["ollama"].enabled is True
    assert config.llm.providers["ollama"].model == "qwen2.5:7b"
    assert config.llm.providers["ollama"].base_url == "http://localhost:11434"


def test_load_config_missing_file_mentions_setup(tmp_path):
    with pytest.raises(FileNotFoundError, match="oc setup"):
        load_config(str(tmp_path))


def test_load_config_rejects_flat_structure(tmp_path):
    plano = 'version: "1.0"\nllm:\n  provider: ollama\n  model: qwen3\n'
    with pytest.raises(ValueError, match="inválido"):
        load_config(str(_escribir(tmp_path, plano)))


def test_load_config_rejects_default_provider_not_in_providers(tmp_path):
    texto = (
        'version: "1.0"\n'
        "llm:\n"
        "  default_provider: openai\n"
        "  providers:\n"
        "    ollama:\n"
        "      model: qwen2.5:7b\n"
    )
    with pytest.raises(ValueError, match="inválido"):
        load_config(str(_escribir(tmp_path, texto)))


def test_load_config_rejects_unknown_root_field(tmp_path):
    with pytest.raises(ValueError, match="inválido"):
        load_config(str(_escribir(tmp_path, YAML_ANIDADO + "campo_extra: true\n")))


def test_load_config_rejects_disabled_default_provider(tmp_path):
    texto = (
        'version: "1.0"\n'
        "llm:\n"
        "  default_provider: ollama\n"
        "  providers:\n"
        "    ollama:\n"
        "      enabled: false\n"
        "      model: qwen2.5:7b\n"
    )
    with pytest.raises(ValueError, match="deshabilitado"):
        load_config(str(_escribir(tmp_path, texto)))


def test_crear_config_roundtrips_through_load_config(tmp_path):
    crear_config(str(tmp_path))

    config = load_config(str(tmp_path))

    assert config.llm.default_provider == "ollama"
    assert config.llm.providers["ollama"].model == "qwen2.5:7b"
    assert config.llm.providers["ollama"].base_url == "http://localhost:11434"
