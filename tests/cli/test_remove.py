"""Tests for ``oc remove``.

Spec: openspec/changes/2026-12-09-add-remove-command/specs/cli-layer/spec.md
"""

from pathlib import Path

import pytest
from typer.testing import CliRunner

from cli.main import app
from core.ingestion.assembler import ensamblar_documento
from core.query import añadir_relacion, leer_relaciones
from schemas.documento import DependenciaDocumento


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
    return tmp_path


@pytest.fixture
def sin_proyecto(tmp_path: Path, monkeypatch) -> Path:
    monkeypatch.chdir(tmp_path)
    return tmp_path


def _escribir_doc(directorio: Path, titulo: str, doc_id: str) -> Path:
    doc = ensamblar_documento(
        "Cuerpo del documento.",
        {"titulo": titulo, "tags": [], "conceptos": [], "resumen": "Resumen."},
        {"id": "fuente-origen", "tipo": "pdf", "archivo_original": "origen.pdf"},
    )
    doc.id = doc_id
    directorio.mkdir(parents=True, exist_ok=True)
    destino = directorio / f"{doc_id}.md"
    destino.write_text(doc.to_markdown("Cuerpo del documento."), encoding="utf-8")
    return destino


def _escribir_con_dependencia(
    directorio: Path, titulo: str, doc_id: str, destino_id: str
) -> Path:
    doc = ensamblar_documento(
        "Cuerpo del documento.",
        {"titulo": titulo, "tags": [], "conceptos": [], "resumen": "Resumen."},
        {"id": "fuente-origen", "tipo": "pdf", "archivo_original": "origen.pdf"},
    )
    doc.id = doc_id
    doc.basado_en = [
        DependenciaDocumento(
            documento_id=destino_id, hash_cuerpo="sha256:" + "b" * 64
        )
    ]
    directorio.mkdir(parents=True, exist_ok=True)
    ruta = directorio / f"{doc_id}.md"
    ruta.write_text(doc.to_markdown("Cuerpo del documento."), encoding="utf-8")
    return ruta


def test_confirmacion_elimina_el_documento(runner, proyecto):
    ruta = _escribir_doc(proyecto / "00_inbox", "Alfa", "alfa")

    resultado = runner.invoke(app, ["remove", "alfa"], input="y\n")

    assert resultado.exit_code == 0, resultado.output
    assert "¿Eliminar 'alfa'?" in resultado.output
    assert (
        "✓ Documento 'alfa' eliminado; 0 referencias purgadas en 0 documentos"
        in resultado.output
    )
    assert not ruta.exists()


def test_yes_salta_el_prompt(runner, proyecto):
    ruta = _escribir_doc(proyecto / "00_inbox", "Alfa", "alfa")

    resultado = runner.invoke(app, ["remove", "alfa", "--yes"])

    assert resultado.exit_code == 0, resultado.output
    assert "¿Eliminar" not in resultado.output
    assert not ruta.exists()


def test_cancelacion_amarilla_sin_escribir(runner, proyecto):
    ruta = _escribir_doc(proyecto / "00_inbox", "Alfa", "alfa")
    antes = ruta.read_bytes()

    resultado = runner.invoke(app, ["remove", "alfa"], input="n\n")

    assert resultado.exit_code == 0, resultado.output
    assert "Cancelado. No se eliminó ningún archivo." in resultado.output
    assert ruta.read_bytes() == antes


def test_referencias_sin_cascade_sale_2_sin_prompt(runner, proyecto):
    origen = _escribir_doc(proyecto / "00_inbox", "Origen", "origen")
    _escribir_doc(proyecto / "10_docs", "Destino", "destino")
    añadir_relacion(proyecto, "destino", "origen", "apoya")
    antes = origen.read_bytes()

    resultado = runner.invoke(app, ["remove", "origen"])

    assert resultado.exit_code == 2, resultado.output
    assert "1 referencias entrantes en 1 documentos" in resultado.output
    assert "--cascade" in resultado.output
    assert "¿Eliminar" not in resultado.output
    assert origen.read_bytes() == antes


def test_cascade_purga_y_reporta_conteos(runner, proyecto):
    origen = _escribir_doc(proyecto / "00_inbox", "Origen", "origen")
    _escribir_doc(proyecto / "10_docs", "Destino", "destino")
    _escribir_con_dependencia(proyecto / "10_docs", "Tercero", "tercero", "origen")
    añadir_relacion(proyecto, "destino", "origen", "apoya")

    resultado = runner.invoke(app, ["remove", "origen", "--cascade", "--yes"])

    assert resultado.exit_code == 0, resultado.output
    assert "2 referencias purgadas en 2 documentos" in resultado.output
    assert not origen.exists()
    assert leer_relaciones(proyecto, "destino") == []


def test_documento_inexistente_sale_2(runner, proyecto):
    resultado = runner.invoke(app, ["remove", "fantasma", "--yes"])

    assert resultado.exit_code == 2, resultado.output
    assert "No existe el documento" in resultado.output


def test_sin_proyecto_sale_2(runner, sin_proyecto):
    resultado = runner.invoke(app, ["remove", "alfa", "--yes"])

    assert resultado.exit_code == 2, resultado.output
    assert "oc init" in resultado.output
