"""Tests for ``oc generate criterion``.

Spec: openspec/changes/2026-12-10-add-criterion-document-type/specs/cli-layer/spec.md
"""

from pathlib import Path

import pytest
from typer.testing import CliRunner

from cli.main import app
from schemas.documento import DocumentoMetadata


@pytest.fixture
def runner() -> CliRunner:
    return CliRunner()


@pytest.fixture(autouse=True)
def _columnas(monkeypatch):
    monkeypatch.setenv("COLUMNS", "200")


@pytest.fixture
def proyecto(tmp_path: Path, monkeypatch) -> Path:
    monkeypatch.chdir(tmp_path)
    (tmp_path / "00_inbox").mkdir()
    (tmp_path / "10_docs").mkdir()
    (tmp_path / "_meta").mkdir()
    return tmp_path


@pytest.fixture
def sin_proyecto(tmp_path: Path, monkeypatch) -> Path:
    monkeypatch.chdir(tmp_path)
    return tmp_path


def test_generate_criterion_creates_the_file(runner, proyecto):
    resultado = runner.invoke(
        app,
        [
            "generate",
            "criterion",
            "Preferir fuentes primarias",
            "--nivel",
            "preferencia",
            "--ambito",
            "personal",
        ],
    )

    assert resultado.exit_code == 0, resultado.output
    destino = proyecto / "00_inbox" / "preferir-fuentes-primarias.md"
    assert destino.exists()
    assert "✓ Criterio 'preferir-fuentes-primarias' creado en" in resultado.output
    assert "00_inbox/preferir-fuentes-primarias.md" in resultado.output
    metadata = DocumentoMetadata.desde_markdown(
        destino.read_text(encoding="utf-8")
    )
    assert metadata.tipo == "criterio"
    assert metadata.ambito == "personal"


def test_generate_criterion_invalid_level_lists_the_four_values(runner, proyecto):
    resultado = runner.invoke(
        app,
        ["generate", "criterion", "Un criterio", "--nivel", "vital"],
    )

    assert resultado.exit_code == 2
    for nivel in ("preferencia", "obligacion", "restriccion", "excepcion"):
        assert nivel in resultado.output
    assert list((proyecto / "00_inbox").iterdir()) == []


def test_generate_criterion_duplicate_exits_2_without_writing(runner, proyecto):
    args = ["generate", "criterion", "Preferir fuentes primarias", "--nivel", "preferencia"]
    primero = runner.invoke(app, args)
    assert primero.exit_code == 0, primero.output
    destino = proyecto / "00_inbox" / "preferir-fuentes-primarias.md"
    antes = destino.read_bytes()

    segundo = runner.invoke(app, args)

    assert segundo.exit_code == 2
    assert "Ya existe un documento con el id 'preferir-fuentes-primarias'" in segundo.output
    assert destino.read_bytes() == antes
    assert len(list((proyecto / "00_inbox").glob("*.md"))) == 1


def test_generate_criterion_without_project_fails_with_oc_init(runner, sin_proyecto):
    resultado = runner.invoke(
        app,
        ["generate", "criterion", "Un criterio", "--nivel", "preferencia"],
    )

    assert resultado.exit_code == 2
    assert "Error:" in resultado.output
    assert "oc init" in resultado.output


def test_generate_criterion_description_lands_in_the_body(runner, proyecto):
    resultado = runner.invoke(
        app,
        [
            "generate",
            "criterion",
            "Preferir fuentes primarias",
            "--nivel",
            "preferencia",
            "--descripcion",
            "Cito siempre que pueda.",
        ],
    )

    assert resultado.exit_code == 0, resultado.output
    texto = (proyecto / "00_inbox" / "preferir-fuentes-primarias.md").read_text(
        encoding="utf-8"
    )
    assert "## Preferencia" in texto
    assert texto.index("Cito siempre que pueda.") < texto.index("## Motivación")


def test_generate_criterion_does_not_read_config_or_use_llm(runner, proyecto, monkeypatch):
    monkeypatch.setattr(
        "cli.main.load_config",
        lambda: pytest.fail("generate criterion no debe leer config.yaml"),
    )
    monkeypatch.setattr(
        "cli.main.crear_llm",
        lambda config: pytest.fail("generate criterion no debe usar el LLM"),
    )

    resultado = runner.invoke(
        app,
        ["generate", "criterion", "Un criterio", "--nivel", "obligacion"],
    )

    assert resultado.exit_code == 0, resultado.output
    assert (proyecto / "00_inbox" / "un-criterio.md").exists()
