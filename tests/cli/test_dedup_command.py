"""Tests for ``oc dedup``.

Spec: openspec/changes/2026-12-13-add-dedup-command/specs/cli-layer/spec.md
"""

from pathlib import Path

import pytest
from typer.testing import CliRunner

from cli.main import app

FIXTURE_PDF = Path(__file__).resolve().parents[1] / "fixtures" / "minimal.pdf"


@pytest.fixture
def runner() -> CliRunner:
    return CliRunner()


@pytest.fixture(autouse=True)
def _columnas(monkeypatch):
    monkeypatch.setenv("COLUMNS", "200")


@pytest.fixture
def directorio(tmp_path: Path, monkeypatch) -> Path:
    monkeypatch.chdir(tmp_path)
    destino = tmp_path / "pdfs"
    destino.mkdir()
    return destino


def _copiar_pdf(destino: Path) -> Path:
    destino.write_bytes(FIXTURE_PDF.read_bytes())
    return destino


def test_dry_run_muestra_tabla_y_exit_1(runner, directorio):
    _copiar_pdf(directorio / "Primero.pdf")
    _copiar_pdf(directorio / "Segundo.pdf")

    resultado = runner.invoke(app, ["dedup", str(directorio)])

    assert resultado.exit_code == 1, resultado.output
    assert "PDFs duplicados" in resultado.output
    assert "Primero.pdf" in resultado.output
    assert "Segundo.pdf" in resultado.output
    assert "100%" in resultado.output
    assert (directorio / "Primero.pdf").exists()
    assert (directorio / "Segundo.pdf").exists()


def test_delete_conserva_el_nombre_con_separador(runner, directorio):
    limpio = _copiar_pdf(directorio / "Autor__Titulo.pdf")
    otro = _copiar_pdf(directorio / "copia.pdf")

    resultado = runner.invoke(app, ["dedup", str(directorio), "--delete"])

    assert resultado.exit_code == 0, resultado.output
    assert limpio.exists()
    assert not otro.exists()
    assert "Eliminados: 1 archivos · Conservados: 1 archivos" in resultado.output


def test_sin_pdfs_exit_0(runner, directorio):
    resultado = runner.invoke(app, ["dedup", str(directorio)])

    assert resultado.exit_code == 0, resultado.output
    assert "No se encontraron archivos PDF" in resultado.output


def test_directorio_inexistente_exit_2(runner, directorio):
    resultado = runner.invoke(app, ["dedup", str(directorio / "no-existe")])

    assert resultado.exit_code == 2, resultado.output
    assert "Error:" in resultado.output


def test_threshold_cero_exit_2(runner, directorio):
    _copiar_pdf(directorio / "Primero.pdf")

    resultado = runner.invoke(app, ["dedup", str(directorio), "--threshold", "0"])

    assert resultado.exit_code == 2, resultado.output
    assert "Error:" in resultado.output


def test_threshold_mayor_que_cien_exit_2(runner, directorio):
    _copiar_pdf(directorio / "Primero.pdf")

    resultado = runner.invoke(app, ["dedup", str(directorio), "--threshold", "150"])

    assert resultado.exit_code == 2, resultado.output
    assert "Error:" in resultado.output


def test_pdf_ilegible_avisa_y_no_aborta(runner, directorio):
    # Cabecera PDF válida pero contenido corrupto: MarkItDown no puede convertirlo.
    (directorio / "malo.pdf").write_bytes(
        b"%PDF-1.4\nesto no es un PDF valido\n%%EOF\n"
    )
    _copiar_pdf(directorio / "Primero.pdf")
    _copiar_pdf(directorio / "Segundo.pdf")

    resultado = runner.invoke(app, ["dedup", str(directorio)])

    assert resultado.exit_code == 1, resultado.output
    assert "No se pudo leer malo.pdf" in resultado.output
    assert "Primero.pdf" in resultado.output


def test_funciona_sin_proyecto_inicializado(runner, directorio, tmp_path):
    _copiar_pdf(directorio / "Primero.pdf")
    _copiar_pdf(directorio / "Segundo.pdf")

    resultado = runner.invoke(app, ["dedup", str(directorio)])

    assert resultado.exit_code == 1, resultado.output
    assert not (tmp_path / "00_inbox").exists()
    assert not (tmp_path / "config.yaml").exists()
