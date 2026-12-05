"""Tests for the ``oc setup`` command.

Spec: openspec/changes/add-cli-setup/specs/cli-layer/spec.md
"""

from types import SimpleNamespace

import pytest
from typer.testing import CliRunner

from cli.config import load_config
from cli.main import app


@pytest.fixture
def runner() -> CliRunner:
    return CliRunner()


@pytest.fixture(autouse=True)
def _columnas(monkeypatch):
    monkeypatch.setenv("COLUMNS", "200")


def _sin_ollama(monkeypatch) -> None:
    monkeypatch.setattr("cli.main.shutil.which", lambda nombre: None)


def _con_ollama(
    monkeypatch,
    salida="NAME ID SIZE MODIFIED\nqwen2.5:7b abc 4GB now\nllama3:8b def 5GB now\n",
) -> None:
    monkeypatch.setattr("cli.main.shutil.which", lambda nombre: "/usr/local/bin/ollama")
    monkeypatch.setattr(
        "cli.main.subprocess.run",
        lambda *args, **kwargs: SimpleNamespace(returncode=0, stdout=salida),
    )


def test_setup_detects_ollama_and_writes_nested_config(tmp_path, monkeypatch, runner):
    monkeypatch.chdir(tmp_path)
    _con_ollama(monkeypatch)

    resultado = runner.invoke(app, ["setup"], input="y\n\n\n")

    assert resultado.exit_code == 0
    config = load_config(str(tmp_path))
    assert config.llm.default_provider == "ollama"
    assert config.llm.providers["ollama"].model == "qwen2.5:7b"
    assert config.llm.providers["ollama"].base_url == "http://localhost:11434"


def test_setup_without_ollama_can_configure_external_provider(tmp_path, monkeypatch, runner):
    monkeypatch.chdir(tmp_path)
    _sin_ollama(monkeypatch)

    resultado = runner.invoke(
        app, ["setup"], input="n\nopenrouter\n\n\n\n"
    )

    assert resultado.exit_code == 0
    config = load_config(str(tmp_path))
    assert config.llm.default_provider == "openrouter"
    provider = config.llm.providers["openrouter"]
    assert provider.model == "gpt-4o-mini"
    assert provider.base_url == "https://openrouter.ai/api/v1"
    assert provider.api_key_env == "OPENROUTER_API_KEY"


def test_setup_declining_overwrite_keeps_config(tmp_path, monkeypatch, runner):
    monkeypatch.chdir(tmp_path)
    config_file = tmp_path / "config.yaml"
    config_file.write_text("MARCADOR ORIGINAL", encoding="utf-8")
    _con_ollama(monkeypatch)

    resultado = runner.invoke(app, ["setup"], input="n\n")

    assert resultado.exit_code == 0
    assert config_file.read_text(encoding="utf-8") == "MARCADOR ORIGINAL"


def test_setup_accepting_overwrite_rewrites_config(tmp_path, monkeypatch, runner):
    monkeypatch.chdir(tmp_path)
    config_file = tmp_path / "config.yaml"
    config_file.write_text("viejo: true", encoding="utf-8")
    _con_ollama(monkeypatch)

    resultado = runner.invoke(app, ["setup"], input="y\ny\n\n\n")

    assert resultado.exit_code == 0
    config = load_config(str(tmp_path))
    assert config.llm.default_provider == "ollama"
