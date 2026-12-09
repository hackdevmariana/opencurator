"""Tests for ``oc detect-candidates``.

Spec: openspec/changes/2026-12-09-add-detect-candidates/specs/cli-layer/spec.md
"""

import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from cli.main import app
from core.ingestion.assembler import ensamblar_documento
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
    return tmp_path


def _init(runner: CliRunner):
    return runner.invoke(app, ["init"])


def _escribir_doc(
    directorio: Path,
    titulo: str,
    doc_id: str,
    autor=None,
) -> Path:
    propuestos = {
        "titulo": titulo,
        "tags": [],
        "conceptos": [],
        "resumen": "Resumen del documento.",
    }
    if autor:
        propuestos["autor"] = autor
    doc = ensamblar_documento(
        "Cuerpo del documento.",
        propuestos,
        {
            "id": DocumentoMetadata.generar_id(titulo),
            "tipo": "pdf",
            "archivo_original": "origen.pdf",
        },
    )
    doc.id = doc_id
    directorio.mkdir(parents=True, exist_ok=True)
    destino = directorio / f"{doc_id}.md"
    destino.write_text(doc.to_markdown("Cuerpo del documento."), encoding="utf-8")
    return destino


def _dos_docs_con_autor(proyecto: Path) -> None:
    _escribir_doc(proyecto / "00_inbox", "Alfa", "alfa", autor=["Ludwig von Mises"])
    _escribir_doc(proyecto / "10_docs", "Beta", "beta", autor=["Ludwig Mises"])


def test_detect_candidates_escribe_el_archivo_por_defecto(runner, proyecto):
    assert _init(runner).exit_code == 0
    _dos_docs_con_autor(proyecto)

    resultado = runner.invoke(app, ["detect-candidates"])

    assert resultado.exit_code == 0
    assert (
        "✓ 1 candidatos detectados y guardados en _meta/candidates.json"
        in resultado.output
    )
    ruta = proyecto / "_meta" / "candidates.json"
    datos = json.loads(ruta.read_text(encoding="utf-8"))
    assert datos == [
        {
            "origen": "alfa",
            "destino": "beta",
            "señales": {"autor_compartido": ["Ludwig von Mises"]},
        }
    ]


def test_detect_candidates_output_personalizado_crea_el_padre(runner, proyecto):
    assert _init(runner).exit_code == 0
    _dos_docs_con_autor(proyecto)

    resultado = runner.invoke(
        app, ["detect-candidates", "--output", "salida/candidatos.json"]
    )

    assert resultado.exit_code == 0
    assert "guardados en salida/candidatos.json" in resultado.output
    ruta = proyecto / "salida" / "candidatos.json"
    assert len(json.loads(ruta.read_text(encoding="utf-8"))) == 1
    assert not (proyecto / "_meta" / "candidates.json").exists()


def test_detect_candidates_sin_candidatos_no_escribe(runner, proyecto):
    assert _init(runner).exit_code == 0
    _escribir_doc(proyecto / "00_inbox", "Alfa", "alfa")
    _escribir_doc(proyecto / "10_docs", "Beta", "beta")

    resultado = runner.invoke(app, ["detect-candidates"])

    assert resultado.exit_code == 0
    assert "No se encontraron candidatos" in resultado.output
    assert not (proyecto / "_meta" / "candidates.json").exists()


def test_detect_candidates_sin_proyecto_falla_con_oc_init(runner, proyecto):
    resultado = runner.invoke(app, ["detect-candidates"])

    assert resultado.exit_code == 2
    assert "oc init" in resultado.output


def test_detect_candidates_no_necesita_config_yaml(runner, proyecto):
    (proyecto / "00_inbox").mkdir()
    (proyecto / "10_docs").mkdir()
    _dos_docs_con_autor(proyecto)

    resultado = runner.invoke(app, ["detect-candidates"])

    assert resultado.exit_code == 0
    assert (proyecto / "_meta" / "candidates.json").exists()


def test_detect_candidates_no_modifica_los_documentos(runner, proyecto):
    assert _init(runner).exit_code == 0
    _dos_docs_con_autor(proyecto)
    antes = {
        ruta: ruta.read_bytes()
        for ruta in sorted(proyecto.rglob("*.md"))
        if ruta.is_file()
    }

    assert runner.invoke(app, ["detect-candidates"]).exit_code == 0

    despues = {
        ruta: ruta.read_bytes()
        for ruta in sorted(proyecto.rglob("*.md"))
        if ruta.is_file()
    }
    assert despues == antes
