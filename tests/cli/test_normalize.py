"""Tests for ``oc normalize``.

Spec: openspec/changes/add-normalize/specs/cli-layer/spec.md
"""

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
def _terminal(monkeypatch):
    monkeypatch.setenv("COLUMNS", "200")
    monkeypatch.setenv("LINES", "60")


@pytest.fixture
def proyecto(tmp_path: Path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "00_inbox").mkdir()
    (tmp_path / "10_docs").mkdir()
    return tmp_path


def _escribir_doc(directorio: Path, titulo: str, cuerpo: str) -> Path:
    doc = ensamblar_documento(
        cuerpo,
        {
            "titulo": titulo,
            "tags": [],
            "conceptos": [],
            "resumen": "Resumen del documento.",
        },
        {
            "id": "fuente-origen",
            "tipo": "pdf",
            "archivo_original": "origen.pdf",
        },
    )
    destino = directorio / f"{doc.id}.md"
    destino.write_text(doc.to_markdown(cuerpo), encoding="utf-8")
    return destino


def _cuerpo(ruta: Path) -> str:
    return ruta.read_text(encoding="utf-8").split("---", 2)[2]


def test_sin_opciones_limpia_todo(runner, proyecto):
    doc = _escribir_doc(
        proyecto / "00_inbox",
        "Documento A",
        "el ga-\nto\n42\nesto es\nuna prueba",
    )

    resultado = runner.invoke(app, ["normalize"])

    assert resultado.exit_code == 0, resultado.output
    cuerpo = _cuerpo(doc)
    assert "el gato" in cuerpo
    assert "42" not in cuerpo
    assert "esto es una prueba" in cuerpo
    texto = doc.read_text(encoding="utf-8")
    assert DocumentoMetadata.desde_markdown(texto).titulo == "Documento A"
    assert DocumentoMetadata.desde_markdown(
        texto
    ).hash_cuerpo == DocumentoMetadata.calcular_hash(cuerpo)
    assert "Archivos procesados: 1 · Modificados: 1" in resultado.output


def test_page_numbering_solo_quita_numeros(runner, proyecto):
    doc = _escribir_doc(
        proyecto / "00_inbox", "Documento A", "el ga-\nto\n42\nfin"
    )

    resultado = runner.invoke(app, ["normalize", "--page-numbering"])

    assert resultado.exit_code == 0, resultado.output
    cuerpo = _cuerpo(doc)
    assert "42" not in cuerpo
    assert "el ga-\nto" in cuerpo


def test_line_breaks_solo_une_lineas(runner, proyecto):
    doc = _escribir_doc(
        proyecto / "00_inbox", "Documento A", "el ga-\nto\n42\nfin"
    )

    resultado = runner.invoke(app, ["normalize", "--line-breaks"])

    assert resultado.exit_code == 0, resultado.output
    cuerpo = _cuerpo(doc)
    assert "el gato" in cuerpo
    assert "42" in cuerpo


def test_dry_run_no_modifica(runner, proyecto):
    doc = _escribir_doc(
        proyecto / "00_inbox", "Documento A", "el ga-\nto\n42\nfin"
    )
    antes = doc.read_text(encoding="utf-8")

    resultado = runner.invoke(app, ["normalize", "--dry-run"])

    assert resultado.exit_code == 0, resultado.output
    assert doc.read_text(encoding="utf-8") == antes
    assert "Se normalizaría:" in resultado.output
    assert "el gato" in resultado.output


def test_archivo_individual(runner, proyecto):
    primero = _escribir_doc(
        proyecto / "00_inbox", "Documento A", "el ga-\nto"
    )
    segundo = _escribir_doc(
        proyecto / "00_inbox", "Documento B", "ca-\nsa"
    )

    resultado = runner.invoke(
        app, ["normalize", str(primero.relative_to(proyecto))]
    )

    assert resultado.exit_code == 0, resultado.output
    assert "el gato" in _cuerpo(primero)
    assert "ca-\nsa" in _cuerpo(segundo)
    assert "Modificados: 1" in resultado.output


def test_directorio(runner, proyecto):
    dentro = _escribir_doc(
        proyecto / "10_docs", "Documento B", "ca-\nsa"
    )
    fuera = _escribir_doc(
        proyecto / "00_inbox", "Documento A", "el ga-\nto"
    )

    resultado = runner.invoke(app, ["normalize", "10_docs"])

    assert resultado.exit_code == 0, resultado.output
    assert "casa" in _cuerpo(dentro)
    assert "el ga-\nto" in _cuerpo(fuera)


def test_sin_frontmatter_avisa_y_salta(runner, proyecto):
    roto = proyecto / "00_inbox" / "roto.md"
    roto.write_text("el ga-\nto\n", encoding="utf-8")

    resultado = runner.invoke(app, ["normalize"])

    assert resultado.exit_code == 0, resultado.output
    assert "Omitido:" in resultado.output
    assert roto.read_text(encoding="utf-8") == "el ga-\nto\n"
    assert "Modificados: 0" in resultado.output


def test_ruta_inexistente_sale_con_dos(runner, proyecto):
    resultado = runner.invoke(app, ["normalize", "no_existe"])

    assert resultado.exit_code == 2
    assert "no_existe" in resultado.output
