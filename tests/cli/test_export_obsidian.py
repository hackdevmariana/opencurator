"""Tests for ``oc export obsidian``.

Spec: openspec/changes/2026-12-09-add-export-obsidian/specs/cli-layer/spec.md
"""

from pathlib import Path

import pytest
from typer.testing import CliRunner

from cli.main import app
from core.ingestion.assembler import ensamblar_documento
from core.query import rutas_documentos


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


def _dos_docs(proyecto: Path) -> None:
    _escribir_doc(proyecto / "00_inbox", "Origen", "origen")
    _escribir_doc(proyecto / "10_docs", "Destino", "destino")


def test_exporta_a_la_ruta_por_defecto(runner, proyecto):
    _dos_docs(proyecto)

    resultado = runner.invoke(app, ["export", "obsidian"])

    assert resultado.exit_code == 0, resultado.output
    assert "_export/obsidian" in resultado.output
    assert "2 documentos exportados" in resultado.output
    assert (proyecto / "_export" / "obsidian" / "origen.md").is_file()
    assert (proyecto / "_export" / "obsidian" / "destino.md").is_file()


def test_output_personalizado_crea_los_padres(runner, proyecto):
    _dos_docs(proyecto)

    resultado = runner.invoke(app, ["export", "obsidian", "--output", "salida/vault"])

    assert resultado.exit_code == 0, resultado.output
    assert "salida/vault" in resultado.output
    assert (proyecto / "salida" / "vault" / "origen.md").is_file()


def test_clean_elimina_huerfanos(runner, proyecto):
    _dos_docs(proyecto)
    salida = proyecto / "_export" / "obsidian"
    salida.mkdir(parents=True)
    huerfano = salida / "borrado.md"
    huerfano.write_text("viejo", encoding="utf-8")

    resultado = runner.invoke(app, ["export", "obsidian", "--clean"])

    assert resultado.exit_code == 0, resultado.output
    assert not huerfano.exists()
    assert (salida / "origen.md").is_file()


def test_omitidos_se_reportan_en_amarillo(runner, proyecto):
    _escribir_doc(proyecto / "00_inbox", "Origen", "origen")
    (proyecto / "00_inbox" / "roto.md").write_text(
        "sin frontmatter\n", encoding="utf-8"
    )

    resultado = runner.invoke(app, ["export", "obsidian"])

    assert resultado.exit_code == 0, resultado.output
    assert "1 documentos exportados" in resultado.output
    assert "Aviso: 1 documentos con frontmatter inválido omitidos" in resultado.output


def test_proyecto_vacio_avisa_sin_crear_carpeta(runner, proyecto):
    resultado = runner.invoke(app, ["export", "obsidian"])

    assert resultado.exit_code == 0, resultado.output
    assert "No hay documentos válidos que exportar" in resultado.output
    assert not (proyecto / "_export").exists()


def test_sin_proyecto_sale_con_codigo_2(runner, sin_proyecto):
    resultado = runner.invoke(app, ["export", "obsidian"])

    assert resultado.exit_code == 2
    assert "oc init" in resultado.output


def test_funciona_sin_config_yaml(runner, proyecto):
    _dos_docs(proyecto)
    assert not (proyecto / "config.yaml").exists()

    resultado = runner.invoke(app, ["export", "obsidian"])

    assert resultado.exit_code == 0, resultado.output


def test_no_modifica_los_originales(runner, proyecto):
    _dos_docs(proyecto)
    originales = {ruta: ruta.read_bytes() for ruta in rutas_documentos(proyecto)}

    resultado = runner.invoke(app, ["export", "obsidian"])

    assert resultado.exit_code == 0, resultado.output
    assert all(ruta.read_bytes() == datos for ruta, datos in originales.items())
