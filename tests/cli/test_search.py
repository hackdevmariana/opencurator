"""Tests for ``oc search``.

Spec: openspec/changes/add-search-stats/specs/cli-layer/spec.md
"""

from pathlib import Path

import pytest
from typer.testing import CliRunner

from cli.main import app
from core.ingestion.assembler import ensamblar_documento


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


def _escribir_doc(
    directorio: Path,
    titulo: str,
    cuerpo: str,
    doc_id: str,
    tags=None,
    conceptos=None,
    autor=None,
) -> Path:
    propuestos = {
        "titulo": titulo,
        "tags": tags or [],
        "conceptos": conceptos or [],
        "resumen": "Resumen.",
    }
    if autor:
        propuestos["autor"] = autor
    doc = ensamblar_documento(
        cuerpo,
        propuestos,
        {"id": "fuente-origen", "tipo": "pdf", "archivo_original": "origen.pdf"},
    )
    doc.id = doc_id
    destino = directorio / f"{doc_id}.md"
    destino.write_text(doc.to_markdown(cuerpo), encoding="utf-8")
    return destino


def test_search_muestra_tabla_y_resumen(runner, proyecto):
    for indice in range(1, 4):
        _escribir_doc(
            proyecto / "00_inbox",
            f"Documento {indice}",
            "Cuerpo con cálculo económico.",
            f"doc-{indice}",
        )

    resultado = runner.invoke(app, ["search", "cálculo económico"])

    assert resultado.exit_code == 0, resultado.output
    for indice in range(1, 4):
        assert f"doc-{indice}" in resultado.output
        assert f"Documento {indice}" in resultado.output
    assert "Cuerpo con cálculo económico." in resultado.output
    assert "Coincidencias: 3" in resultado.output


def test_search_sin_coincidencias_no_es_error(runner, proyecto):
    _escribir_doc(
        proyecto / "00_inbox", "Documento", "Contenido sin interés.", "doc-unico"
    )

    resultado = runner.invoke(app, ["search", "zzz-inexistente"])

    assert resultado.exit_code == 0, resultado.output
    assert "(sin coincidencias)" in resultado.output
    assert "Coincidencias: 0" in resultado.output


def test_search_consulta_vacia(runner, proyecto):
    resultado = runner.invoke(app, ["search", ""])

    assert resultado.exit_code == 0, resultado.output
    assert "(sin coincidencias)" in resultado.output


def test_search_campo_invalido_falla_con_mensaje_rojo(runner, proyecto):
    _escribir_doc(proyecto / "00_inbox", "Documento", "algo", "doc-unico")

    resultado = runner.invoke(app, ["search", "algo", "--campo", "titulo"])

    assert resultado.exit_code == 2
    assert "Error:" in resultado.output
    assert "Campo de búsqueda inválido" in resultado.output
    assert "titulo" in resultado.output
    assert "Traceback" not in resultado.output


def test_search_campo_autor_pasa_a_core(runner, proyecto):
    _escribir_doc(
        proyecto / "00_inbox",
        "Documento",
        "Cuerpo cualquiera.",
        "doc-unico",
        autor=["Murray N. Rothbard"],
    )

    resultado = runner.invoke(app, ["search", "murray", "--campo", "autor"])

    assert resultado.exit_code == 0, resultado.output
    assert "doc-unico" in resultado.output
    assert "Coincidencias: 1" in resultado.output


def test_search_limite_recorta_filas_pero_no_el_resumen(runner, proyecto):
    for indice in range(1, 6):
        _escribir_doc(
            proyecto / "00_inbox",
            f"Documento {indice}",
            "algo en el cuerpo",
            f"doc-{indice}",
        )

    resultado = runner.invoke(app, ["search", "algo", "--limite", "2"])

    assert resultado.exit_code == 0, resultado.output
    assert "Coincidencias: 5" in resultado.output
    visibles = [indice for indice in range(1, 6) if f"doc-{indice}" in resultado.output]
    assert visibles == [1, 2]


def test_search_limite_menor_a_uno_falla(runner, proyecto):
    resultado = runner.invoke(app, ["search", "algo", "--limite", "0"])

    assert resultado.exit_code == 2
    assert "Error:" in resultado.output
    assert "--limite debe ser 1 o mayor." in resultado.output


def test_search_sin_proyecto_falla(runner, sin_proyecto):
    resultado = runner.invoke(app, ["search", "algo"])

    assert resultado.exit_code == 2
    assert "Error:" in resultado.output
    assert "oc init" in resultado.output
