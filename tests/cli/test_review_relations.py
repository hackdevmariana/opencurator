"""Tests for ``oc review-relations``.

Spec: openspec/changes/2026-12-09-add-review-relations/specs/cli-layer/spec.md
"""

import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from cli.main import app
from core.ingestion.assembler import ensamblar_documento
from core.query import añadir_relacion, leer_relaciones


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


def _propuesta(
    origen: str = "origen",
    destino: str = "destino",
    tipo: str = "apoya",
    justificacion: str = "Comparten la misma tesis.",
    confianza: float = 0.91,
) -> dict:
    return {
        "origen": origen,
        "destino": destino,
        "tipo": tipo,
        "justificacion": justificacion,
        "confianza": confianza,
    }


def _escribir_propuestas(
    proyecto: Path, propuestas: list, nombre: str = "propuestas.json"
) -> None:
    (proyecto / nombre).write_text(
        json.dumps(propuestas, ensure_ascii=False), encoding="utf-8"
    )


def test_aceptar_escribe_relacion_verificada(runner, proyecto):
    _dos_docs(proyecto)
    _escribir_propuestas(proyecto, [_propuesta()])

    resultado = runner.invoke(app, ["review-relations"], input="a\n")

    assert resultado.exit_code == 0, resultado.output
    assert "Propuesta 1/1" in resultado.output
    relaciones = leer_relaciones(proyecto, "origen")
    assert len(relaciones) == 1
    relacion = relaciones[0]
    assert relacion.destino == "destino"
    assert relacion.tipo == "apoya"
    assert relacion.origen == "ia"
    assert relacion.estado == "verificado"
    assert relacion.nota == "Comparten la misma tesis."
    assert "1 aceptadas, 0 guardadas como propuesta" in resultado.output
    assert "✓" in resultado.output


def test_guardar_como_propuesta_escribe_estado_propuesto(runner, proyecto):
    _dos_docs(proyecto)
    _escribir_propuestas(proyecto, [_propuesta()])

    resultado = runner.invoke(app, ["review-relations"], input="p\n")

    assert resultado.exit_code == 0, resultado.output
    relacion = leer_relaciones(proyecto, "origen")[0]
    assert relacion.origen == "ia"
    assert relacion.estado == "propuesto"
    assert relacion.nota == "Comparten la misma tesis."
    assert "0 aceptadas, 1 guardadas como propuesta" in resultado.output


def test_rechazar_no_escribe_nada(runner, proyecto):
    _dos_docs(proyecto)
    _escribir_propuestas(proyecto, [_propuesta()])

    resultado = runner.invoke(app, ["review-relations"], input="r\n")

    assert resultado.exit_code == 0, resultado.output
    assert leer_relaciones(proyecto, "origen") == []
    assert "0 aceptadas, 0 guardadas como propuesta, 1 rechazadas" in resultado.output


def test_duplicado_avisa_en_amarillo_y_cuenta_como_existente(runner, proyecto):
    _dos_docs(proyecto)
    añadir_relacion(proyecto, "origen", "destino", "apoya")
    _escribir_propuestas(proyecto, [_propuesta()])

    resultado = runner.invoke(app, ["review-relations"], input="a\n")

    assert resultado.exit_code == 0, resultado.output
    assert "ya existe" in resultado.output
    assert "0 aceptadas, 0 guardadas como propuesta, 0 rechazadas, 1 ya existentes" in resultado.output
    relaciones = leer_relaciones(proyecto, "origen")
    assert len(relaciones) == 1
    assert relaciones[0].origen == "manual"
    assert relaciones[0].estado == "verificado"


def test_json_inexistente_falla_con_exit_2(runner, proyecto):
    _dos_docs(proyecto)

    resultado = runner.invoke(app, ["review-relations"])

    assert resultado.exit_code == 2
    assert "No existe el archivo de propuestas" in resultado.output


def test_json_malformado_falla_con_exit_2(runner, proyecto):
    _dos_docs(proyecto)
    (proyecto / "propuestas.json").write_text("{no es json", encoding="utf-8")

    resultado = runner.invoke(app, ["review-relations"])

    assert resultado.exit_code == 2
    assert "Archivo de propuestas inválido" in resultado.output


def test_json_con_elemento_incompleto_falla_con_exit_2(runner, proyecto):
    _dos_docs(proyecto)
    _escribir_propuestas(proyecto, [{"origen": "origen"}])

    resultado = runner.invoke(app, ["review-relations"])

    assert resultado.exit_code == 2
    assert "faltan las claves" in resultado.output


def test_json_vacio_avisa_y_sale_con_exit_0(runner, proyecto):
    _dos_docs(proyecto)
    _escribir_propuestas(proyecto, [])

    resultado = runner.invoke(app, ["review-relations"])

    assert resultado.exit_code == 0, resultado.output
    assert "No hay propuestas que revisar" in resultado.output
    assert leer_relaciones(proyecto, "origen") == []


def test_salir_conserva_las_decisiones_previas(runner, proyecto):
    _dos_docs(proyecto)
    _escribir_doc(proyecto / "10_docs", "Gamma", "gamma")
    _escribir_propuestas(
        proyecto, [_propuesta(), _propuesta(destino="gamma", confianza=0.8)]
    )

    resultado = runner.invoke(app, ["review-relations"], input="a\ns\n")

    assert resultado.exit_code == 0, resultado.output
    relaciones = leer_relaciones(proyecto, "origen")
    assert len(relaciones) == 1
    assert relaciones[0].destino == "destino"
    assert "1 aceptadas, 0 guardadas como propuesta, 0 rechazadas" in resultado.output


def test_sin_proyecto_falla_con_oc_init(runner, sin_proyecto):
    resultado = runner.invoke(app, ["review-relations"])

    assert resultado.exit_code == 2
    assert "oc init" in resultado.output
