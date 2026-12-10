"""Tests for ``oc verify``.

Spec: openspec/changes/2026-12-10-add-vigencia-tracing/specs/cli-layer/spec.md
"""

from datetime import datetime, timezone
from pathlib import Path

import pytest
from typer.testing import CliRunner

from cli.main import app
from core.ingestion.assembler import ensamblar_documento
from core.query import leer_documento, leer_metadatos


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


CONFIG_CON_CURADOR = """version: "1.0"
curador: "Luis Pérez"
llm:
  default_provider: ollama
  providers:
    ollama:
      enabled: true
      model: qwen2.5:7b
"""


def test_verify_con_defaults(runner, proyecto):
    _escribir_doc(proyecto / "00_inbox", "Alfa", "alfa")

    resultado = runner.invoke(app, ["verify", "alfa"])

    assert resultado.exit_code == 0, resultado.output
    assert "✓ Documento 'alfa' verificado" in resultado.output
    assert "(confianza: medio)" in resultado.output
    doc = leer_metadatos(proyecto, "alfa")
    assert doc.vigencia.estado == "vigente"
    assert doc.vigencia.nivel_confianza == "medio"
    assert doc.vigencia.verificado_por == "manual"
    assert doc.vigencia.fecha_verificacion is not None


def test_verify_aplica_opciones_y_preserva_cuerpo(runner, proyecto):
    _escribir_doc(proyecto / "00_inbox", "Alfa", "alfa")
    _, cuerpo_antes = leer_documento(proyecto, "alfa")

    resultado = runner.invoke(
        app,
        [
            "verify",
            "alfa",
            "--confianza",
            "alto",
            "--fuente",
            "https://ejemplo.org",
            "--verificador",
            "luis",
        ],
    )

    assert resultado.exit_code == 0, resultado.output
    doc = leer_metadatos(proyecto, "alfa")
    assert doc.vigencia.nivel_confianza == "alto"
    assert doc.vigencia.fuente_verificacion == "https://ejemplo.org"
    assert doc.vigencia.verificado_por == "luis"
    _, cuerpo_despues = leer_documento(proyecto, "alfa")
    assert cuerpo_despues == cuerpo_antes


def test_verify_usa_el_slug_del_curador(runner, proyecto):
    (proyecto / "config.yaml").write_text(CONFIG_CON_CURADOR, encoding="utf-8")
    _escribir_doc(proyecto / "00_inbox", "Alfa", "alfa")

    resultado = runner.invoke(app, ["verify", "alfa"])

    assert resultado.exit_code == 0, resultado.output
    assert leer_metadatos(proyecto, "alfa").vigencia.verificado_por == "luis-perez"


def test_verify_caduca_en_se_guarda_a_fin_de_dia(runner, proyecto):
    _escribir_doc(proyecto / "00_inbox", "Alfa", "alfa")

    resultado = runner.invoke(app, ["verify", "alfa", "--caduca-en", "2027-01-02"])

    assert resultado.exit_code == 0, resultado.output
    doc = leer_metadatos(proyecto, "alfa")
    assert doc.vigencia.caduca_en == datetime(
        2027, 1, 2, 23, 59, 59, tzinfo=timezone.utc
    )


def test_verify_confianza_invalida_no_escribe(runner, proyecto):
    ruta = _escribir_doc(proyecto / "00_inbox", "Alfa", "alfa")
    antes = ruta.read_text(encoding="utf-8")

    resultado = runner.invoke(app, ["verify", "alfa", "--confianza", "altisimo"])

    assert resultado.exit_code == 2
    assert "Error:" in resultado.output
    for allowed in ("alto", "medio", "bajo"):
        assert allowed in resultado.output
    assert ruta.read_text(encoding="utf-8") == antes


def test_verify_caduca_en_invalido_falla(runner, proyecto):
    ruta = _escribir_doc(proyecto / "00_inbox", "Alfa", "alfa")
    antes = ruta.read_text(encoding="utf-8")

    resultado = runner.invoke(app, ["verify", "alfa", "--caduca-en", "2026-13-45"])

    assert resultado.exit_code == 2
    assert "Error:" in resultado.output
    assert "YYYY-MM-DD" in resultado.output
    assert ruta.read_text(encoding="utf-8") == antes


def test_verify_documento_desconocido_falla(runner, proyecto):
    resultado = runner.invoke(app, ["verify", "fantasma"])

    assert resultado.exit_code == 2
    assert "Error:" in resultado.output


def test_verify_sin_proyecto_falla(runner, sin_proyecto):
    resultado = runner.invoke(app, ["verify", "alfa"])

    assert resultado.exit_code == 2
    assert "Error:" in resultado.output
    assert "oc init" in resultado.output
