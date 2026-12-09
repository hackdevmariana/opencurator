"""Tests for ``oc link``.

Spec: openspec/changes/add-link-command/specs/cli-layer/spec.md
"""

from pathlib import Path

import pytest
from typer.testing import CliRunner

from cli.main import app
from core.ingestion.assembler import ensamblar_documento
from core.query import leer_documento, leer_relaciones
from schemas.relacion import TIPOS_RELACION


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


def test_link_crea_relacion_y_confirma(runner, proyecto):
    _escribir_doc(proyecto / "00_inbox", "Origen", "origen")
    _escribir_doc(proyecto / "10_docs", "Destino", "destino")

    resultado = runner.invoke(
        app, ["link", "origen", "destino", "--tipo", "apoya"]
    )

    assert resultado.exit_code == 0, resultado.output
    assert "Relación apoya creada: origen → destino" in resultado.output
    relaciones = leer_relaciones(proyecto, "origen")
    assert len(relaciones) == 1
    assert relaciones[0].destino == "destino"
    assert relaciones[0].tipo == "apoya"
    assert relaciones[0].origen == "manual"
    assert relaciones[0].estado == "verificado"


def test_link_muestra_los_argumentos_tal_cual(runner, proyecto):
    ruta_origen = _escribir_doc(proyecto / "00_inbox", "Origen", "origen")
    ruta_destino = _escribir_doc(proyecto / "10_docs", "Destino", "destino")
    ruta_origen.rename(ruta_origen.with_name("Origen.md"))
    ruta_destino.rename(ruta_destino.with_name("Destino.md"))

    resultado = runner.invoke(
        app, ["link", "Origen", "Destino", "--tipo", "cita", "--nota", "ver p. 3"]
    )

    assert resultado.exit_code == 0, resultado.output
    assert "Relación cita creada: Origen → Destino" in resultado.output
    relaciones = leer_relaciones(proyecto, "origen")
    assert relaciones[0].nota == "ver p. 3"
    assert relaciones[0].destino == "destino"


def test_link_preserva_el_cuerpo(runner, proyecto):
    _escribir_doc(proyecto / "00_inbox", "Origen", "origen")
    _escribir_doc(proyecto / "10_docs", "Destino", "destino")
    _, cuerpo_antes = leer_documento(proyecto, "origen")

    runner.invoke(app, ["link", "origen", "destino", "--tipo", "refuta"])

    _, cuerpo_despues = leer_documento(proyecto, "origen")
    assert cuerpo_despues == cuerpo_antes


def test_link_duplicado_avisa_sin_escribir(runner, proyecto):
    ruta = _escribir_doc(proyecto / "00_inbox", "Origen", "origen")
    _escribir_doc(proyecto / "10_docs", "Destino", "destino")
    runner.invoke(app, ["link", "origen", "destino", "--tipo", "apoya"])
    antes = ruta.read_text(encoding="utf-8")

    resultado = runner.invoke(
        app, ["link", "origen", "destino", "--tipo", "apoya", "--nota", "otra"]
    )

    assert resultado.exit_code == 0, resultado.output
    assert "La relación ya existe" in resultado.output
    assert ruta.read_text(encoding="utf-8") == antes
    assert len(leer_relaciones(proyecto, "origen")) == 1


def test_link_tipo_invalido_falla_listando_permitidos(runner, proyecto):
    _escribir_doc(proyecto / "00_inbox", "Origen", "origen")
    _escribir_doc(proyecto / "10_docs", "Destino", "destino")

    resultado = runner.invoke(
        app, ["link", "origen", "destino", "--tipo", "relacionado_con"]
    )

    assert resultado.exit_code == 2
    assert "Error:" in resultado.output
    for permitido in TIPOS_RELACION:
        assert permitido in resultado.output
    assert leer_relaciones(proyecto, "origen") == []


def test_link_destino_inexistente_falla(runner, proyecto):
    _escribir_doc(proyecto / "00_inbox", "Origen", "origen")

    resultado = runner.invoke(
        app, ["link", "origen", "inexistente", "--tipo", "apoya"]
    )

    assert resultado.exit_code == 2
    assert "Error:" in resultado.output
    assert "No existe el documento" in resultado.output


def test_link_auto_relacion_falla(runner, proyecto):
    _escribir_doc(proyecto / "00_inbox", "Origen", "origen")

    resultado = runner.invoke(app, ["link", "origen", "origen", "--tipo", "apoya"])

    assert resultado.exit_code == 2
    assert "consigo mismo" in resultado.output
    assert leer_relaciones(proyecto, "origen") == []


def test_link_sin_proyecto_falla(runner, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)

    resultado = runner.invoke(app, ["link", "a", "b", "--tipo", "apoya"])

    assert resultado.exit_code == 2
    assert "Error:" in resultado.output
    assert "oc init" in resultado.output
