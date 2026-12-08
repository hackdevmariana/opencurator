"""Tests for ``oc note``.

Spec: openspec/changes/add-note-command/specs/cli-layer/spec.md
"""

from pathlib import Path

import pytest
from typer.testing import CliRunner

from cli.main import app
from core.ingestion.assembler import ensamblar_documento
from core.query import leer_notas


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


def test_note_con_argumentos_agrega_y_confirma(runner, proyecto):
    _escribir_doc(proyecto / "00_inbox", "Mi documento", "mi-doc")

    resultado = runner.invoke(app, ["note", "mi-doc", "revisar página 12"])

    assert resultado.exit_code == 0, resultado.output
    assert "Nota añadida a mi-doc" in resultado.output
    assert [nota.contenido for nota in leer_notas(proyecto, "mi-doc")] == [
        "revisar página 12"
    ]


def test_note_sin_argumentos_pregunta_documento_y_nota(runner, proyecto):
    _escribir_doc(proyecto / "00_inbox", "Mi documento", "mi-doc")

    resultado = runner.invoke(app, ["note"], input="mi-doc\nrevisar página 12\n")

    assert resultado.exit_code == 0, resultado.output
    assert "Documento:" in resultado.output
    assert "Nota:" in resultado.output
    assert [nota.contenido for nota in leer_notas(proyecto, "mi-doc")] == [
        "revisar página 12"
    ]


def test_note_solo_documento_pregunta_nota(runner, proyecto):
    _escribir_doc(proyecto / "00_inbox", "Mi documento", "mi-doc")

    resultado = runner.invoke(app, ["note", "mi-doc"], input="revisar página 12\n")

    assert resultado.exit_code == 0, resultado.output
    assert [nota.contenido for nota in leer_notas(proyecto, "mi-doc")] == [
        "revisar página 12"
    ]


def test_note_file_suministra_contenido(runner, proyecto):
    _escribir_doc(proyecto / "00_inbox", "Mi documento", "mi-doc")
    anotacion = proyecto / "anotacion.txt"
    anotacion.write_text("revisar página 12", encoding="utf-8")

    resultado = runner.invoke(app, ["note", "mi-doc", "--file", str(anotacion)])

    assert resultado.exit_code == 0, resultado.output
    assert [nota.contenido for nota in leer_notas(proyecto, "mi-doc")] == [
        "revisar página 12"
    ]


def test_note_contenido_vacio_falla_sin_escribir(runner, proyecto):
    _escribir_doc(proyecto / "00_inbox", "Mi documento", "mi-doc")

    resultado = runner.invoke(app, ["note", "mi-doc", "   "])

    assert resultado.exit_code == 2
    assert "Error:" in resultado.output
    assert leer_notas(proyecto, "mi-doc") == []


def test_note_documento_desconocido_falla(runner, proyecto):
    _escribir_doc(proyecto / "00_inbox", "Mi documento", "mi-doc")

    resultado = runner.invoke(app, ["note", "inexistente", "algo"])

    assert resultado.exit_code == 2
    assert "No existe el documento" in resultado.output
    assert [nota.contenido for nota in leer_notas(proyecto, "mi-doc")] == []


def test_note_sin_proyecto_falla(runner, sin_proyecto):
    resultado = runner.invoke(app, ["note", "mi-doc", "algo"])

    assert resultado.exit_code == 2
    assert "Error:" in resultado.output
    assert "oc init" in resultado.output


def test_note_acumula_en_orden(runner, proyecto):
    _escribir_doc(proyecto / "00_inbox", "Mi documento", "mi-doc")

    primera = runner.invoke(app, ["note", "mi-doc", "primera"])
    segunda = runner.invoke(app, ["note", "mi-doc", "segunda"])

    assert primera.exit_code == 0, primera.output
    assert segunda.exit_code == 0, segunda.output
    assert [nota.contenido for nota in leer_notas(proyecto, "mi-doc")] == [
        "primera",
        "segunda",
    ]
