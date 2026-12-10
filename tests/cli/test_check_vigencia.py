"""Tests for ``oc check-vigencia``.

Spec: openspec/changes/2026-12-10-add-vigencia-tracing/specs/cli-layer/spec.md
"""

from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from typer.testing import CliRunner

from cli.main import app
from core.ingestion.assembler import ensamblar_documento
from schemas.revision import VigenciaMetadata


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


def _escribir_vigente(
    directorio: Path,
    titulo: str,
    doc_id: str,
    *,
    dias_desde_verificacion: int | None = None,
    nivel_confianza: str | None = None,
    verificado_por: str | None = None,
    caduca_en: datetime | None = None,
) -> Path:
    fecha = (
        None
        if dias_desde_verificacion is None
        else datetime.now(timezone.utc) - timedelta(days=dias_desde_verificacion)
    )
    doc = ensamblar_documento(
        "Cuerpo del documento.",
        {"titulo": titulo, "tags": [], "conceptos": [], "resumen": "Resumen."},
        {"id": "fuente-origen", "tipo": "pdf", "archivo_original": "origen.pdf"},
    )
    doc.id = doc_id
    doc.vigencia = VigenciaMetadata(
        fecha_verificacion=fecha,
        nivel_confianza=nivel_confianza,
        verificado_por=verificado_por,
        caduca_en=caduca_en,
    )
    directorio.mkdir(parents=True, exist_ok=True)
    destino = directorio / f"{doc_id}.md"
    destino.write_text(doc.to_markdown("Cuerpo del documento."), encoding="utf-8")
    return destino


def test_check_vigencia_filtra_por_umbral(runner, proyecto):
    _escribir_vigente(
        proyecto / "00_inbox",
        "Reciente",
        "reciente",
        dias_desde_verificacion=10,
        nivel_confianza="alto",
        verificado_por="luis",
    )
    _escribir_vigente(
        proyecto / "10_docs",
        "Viejo",
        "viejo",
        dias_desde_verificacion=200,
        nivel_confianza="medio",
        verificado_por="ana",
    )
    _escribir_vigente(proyecto / "10_docs", "Sin fecha", "sin-fecha")

    resultado = runner.invoke(app, ["check-vigencia"])

    assert resultado.exit_code == 0, resultado.output
    assert "viejo" in resultado.output
    assert "reciente" not in resultado.output
    assert "sin-fecha" not in resultado.output
    assert "200" in resultado.output
    assert "medio" in resultado.output
    assert "ana" in resultado.output
    assert "Aviso: 1 documentos vencidos" in resultado.output


def test_check_vigencia_umbral_personalizado(runner, proyecto):
    _escribir_vigente(
        proyecto / "00_inbox", "Viejo", "viejo", dias_desde_verificacion=200
    )

    resultado = runner.invoke(app, ["check-vigencia", "--dias", "365"])

    assert resultado.exit_code == 0, resultado.output
    assert "✓ No hay documentos vencidos" in resultado.output


def test_check_vigencia_sin_vencidos_mensaje_verde(runner, proyecto):
    _escribir_vigente(
        proyecto / "00_inbox",
        "Reciente",
        "reciente",
        dias_desde_verificacion=10,
        nivel_confianza="alto",
    )

    resultado = runner.invoke(app, ["check-vigencia"])

    assert resultado.exit_code == 0, resultado.output
    assert "✓ No hay documentos vencidos" in resultado.output


def test_check_vigencia_caducados(runner, proyecto):
    ahora = datetime.now(timezone.utc)
    _escribir_vigente(
        proyecto / "00_inbox",
        "Expirado",
        "expirado",
        dias_desde_verificacion=10,
        nivel_confianza="alto",
        caduca_en=ahora - timedelta(days=1),
    )
    _escribir_vigente(
        proyecto / "00_inbox",
        "En plazo",
        "en-plazo",
        dias_desde_verificacion=10,
        nivel_confianza="alto",
        caduca_en=ahora + timedelta(days=30),
    )

    resultado = runner.invoke(app, ["check-vigencia", "--caducados"])

    assert resultado.exit_code == 0, resultado.output
    assert "expirado" in resultado.output
    assert "en-plazo" not in resultado.output


def test_check_vigencia_no_lee_config_ni_llm(runner, proyecto, monkeypatch):
    monkeypatch.setattr(
        "cli.main.load_config",
        lambda: pytest.fail("check-vigencia no debe leer config.yaml"),
    )
    monkeypatch.setattr(
        "cli.main.crear_llm",
        lambda config: pytest.fail("check-vigencia no debe usar el LLM"),
    )
    _escribir_vigente(
        proyecto / "00_inbox", "Viejo", "viejo", dias_desde_verificacion=200
    )

    resultado = runner.invoke(app, ["check-vigencia"])

    assert resultado.exit_code == 0, resultado.output


def test_check_vigencia_sin_proyecto_falla(runner, sin_proyecto):
    resultado = runner.invoke(app, ["check-vigencia"])

    assert resultado.exit_code == 2
    assert "Error:" in resultado.output
    assert "oc init" in resultado.output
