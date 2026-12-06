"""Tests for ``oc deduplicate``.

Spec: openspec/changes/add-deduplication/specs/cli-layer/spec.md
"""

from datetime import datetime, timezone
from pathlib import Path

import pytest
from typer.testing import CliRunner

from cli.main import agrupar_por_hash, app
from core.ingestion.assembler import ensamblar_documento
from schemas.documento import DocumentoMetadata


@pytest.fixture
def runner() -> CliRunner:
    return CliRunner()


@pytest.fixture(autouse=True)
def _columnas(monkeypatch):
    monkeypatch.setenv("COLUMNS", "200")


@pytest.fixture
def proyecto(tmp_path: Path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "00_inbox").mkdir()
    (tmp_path / "10_docs").mkdir()
    return tmp_path


def _escribir_doc(
    directorio: Path,
    titulo: str,
    cuerpo: str = "Cuerpo idéntico del documento.",
    creado: datetime | None = None,
) -> Path:
    doc = ensamblar_documento(
        cuerpo,
        {
            "titulo": titulo,
            "tags": [],
            "conceptos": [],
            "resumen": "Resumen del documento.",
        },
        {
            "id": DocumentoMetadata.generar_id(titulo),
            "tipo": "pdf",
            "archivo_original": "origen.pdf",
        },
    )
    fecha = creado or datetime(2026, 12, 5, tzinfo=timezone.utc)
    doc.fecha_creacion = fecha
    doc.fecha_modificacion = fecha
    destino = directorio / f"{doc.id}.md"
    destino.write_text(doc.to_markdown(cuerpo), encoding="utf-8")
    return destino


def test_agrupar_por_hash_detecta_un_grupo(proyecto):
    _escribir_doc(proyecto / "00_inbox", "Documento A")
    _escribir_doc(proyecto / "10_docs", "Documento B")
    _escribir_doc(proyecto / "00_inbox", "Documento C", cuerpo="Otro cuerpo.")

    archivos = sorted((proyecto / "00_inbox").glob("*.md")) + sorted(
        (proyecto / "10_docs").glob("*.md")
    )
    grupos = agrupar_por_hash(archivos)

    assert len(grupos) == 1
    _, filas = grupos[0]
    assert {ruta.name for _, ruta in filas} == {
        "documento-a.md",
        "documento-b.md",
    }


def test_dry_run_no_elimina_y_exit_1(runner, proyecto):
    a = _escribir_doc(proyecto / "00_inbox", "Documento A")
    b = _escribir_doc(proyecto / "10_docs", "Documento B")

    resultado = runner.invoke(app, ["deduplicate", "--dry-run"])

    assert resultado.exit_code == 1
    assert a.exists() and b.exists()
    assert "Grupo 1" in resultado.output
    assert "Eliminados: 0 archivos" in resultado.output


def test_remove_oldest_conserva_el_mas_antiguo(runner, proyecto):
    nuevo = _escribir_doc(
        proyecto / "00_inbox",
        "Documento A",
        creado=datetime(2026, 12, 5, tzinfo=timezone.utc),
    )
    viejo = _escribir_doc(
        proyecto / "10_docs",
        "Documento B",
        creado=datetime(2026, 12, 4, tzinfo=timezone.utc),
    )

    resultado = runner.invoke(app, ["deduplicate", "--remove-oldest"])

    assert resultado.exit_code == 0
    assert viejo.exists()
    assert not nuevo.exists()
    assert "Eliminados: 1 archivos · Conservados: 1 archivos" in resultado.output


def test_sin_duplicados_exit_0(runner, proyecto):
    _escribir_doc(proyecto / "00_inbox", "Documento A")
    _escribir_doc(proyecto / "00_inbox", "Documento B", cuerpo="Otro cuerpo.")

    resultado = runner.invoke(app, ["deduplicate"])

    assert resultado.exit_code == 0
    assert "No hay documentos duplicados." in resultado.output


def test_modo_interactivo_conserva_la_opcion_elegida(
    runner, proyecto, monkeypatch
):
    monkeypatch.setattr("cli.main._es_interactivo", lambda: True)
    a = _escribir_doc(proyecto / "00_inbox", "Documento A")
    b = _escribir_doc(proyecto / "10_docs", "Documento B")

    resultado = runner.invoke(app, ["deduplicate"], input="2\n")

    assert resultado.exit_code == 0
    assert "¿Qué archivo conservar?" in resultado.output
    assert b.exists()
    assert not a.exists()


def test_sin_tty_se_comporta_como_remove_oldest(runner, proyecto, monkeypatch):
    monkeypatch.setattr("cli.main._es_interactivo", lambda: False)
    nuevo = _escribir_doc(
        proyecto / "00_inbox",
        "Documento A",
        creado=datetime(2026, 12, 5, tzinfo=timezone.utc),
    )
    viejo = _escribir_doc(
        proyecto / "10_docs",
        "Documento B",
        creado=datetime(2026, 12, 4, tzinfo=timezone.utc),
    )

    resultado = runner.invoke(app, ["deduplicate"])

    assert resultado.exit_code == 0
    assert "¿Qué archivo conservar?" not in resultado.output
    assert viejo.exists()
    assert not nuevo.exists()


def test_documento_sin_hash_se_omite_con_aviso(runner, proyecto):
    (proyecto / "00_inbox" / "roto.md").write_text("sin frontmatter", encoding="utf-8")
    _escribir_doc(proyecto / "00_inbox", "Documento A")
    _escribir_doc(proyecto / "10_docs", "Documento B")

    resultado = runner.invoke(app, ["deduplicate", "--dry-run"])

    assert "Omitido:" in resultado.output
    assert "Grupo 1" in resultado.output


def test_sin_proyecto_exit_2(runner, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)

    resultado = runner.invoke(app, ["deduplicate"])

    assert resultado.exit_code == 2
