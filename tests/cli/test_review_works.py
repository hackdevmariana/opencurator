"""Tests for ``oc review-works``.

Spec: openspec/changes/add-review-works/specs/cli-layer/spec.md
"""

import csv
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


def _escribir_doc(
    directorio: Path,
    titulo: str,
    doc_id: str,
    autor=None,
    cuerpo: str = "Cuerpo del documento.",
) -> Path:
    propuestos = {
        "titulo": titulo,
        "tags": [],
        "conceptos": [],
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
    directorio.mkdir(parents=True, exist_ok=True)
    destino = directorio / f"{doc_id}.md"
    destino.write_text(doc.to_markdown(cuerpo), encoding="utf-8")
    return destino


def _proyecto_obras(proyecto: Path) -> None:
    _escribir_doc(
        proyecto / "00_inbox",
        "La acción humana",
        "mises-1",
        ["Ludwig von Mises"],
    )
    _escribir_doc(
        proyecto / "00_inbox", "Burocracia", "mises-2", ["Ludwig von Mises"]
    )
    _escribir_doc(
        proyecto / "10_docs",
        "Democracia",
        "hoppe-1",
        ["Hans-Hermann Hoppe"],
    )
    _escribir_doc(proyecto / "10_docs", "Anónimo", "sin-autor")


def test_sin_argumentos_muestra_autores_y_obras(runner, proyecto):
    _proyecto_obras(proyecto)

    resultado = runner.invoke(app, ["review-works"], input="1\n1\n5\n")

    assert resultado.exit_code == 0, resultado.output
    assert "desconocido" in resultado.output
    assert "Ludwig von Mises" in resultado.output
    assert "Hans-Hermann Hoppe" in resultado.output
    assert "Anónimo" in resultado.output
    assert "✓" in resultado.output
    assert "?" in resultado.output


def test_author_filtra_insensible_a_tildes(runner, proyecto):
    _proyecto_obras(proyecto)

    resultado = runner.invoke(
        app, ["review-works", "--author", "mises", "--dry-run"]
    )

    assert resultado.exit_code == 0, resultado.output
    assert "La acción humana" in resultado.output
    assert "Burocracia" in resultado.output
    assert "Democracia" not in resultado.output
    assert "Anónimo" not in resultado.output


def test_unknown_only_muestra_solo_obras_sin_autor(runner, proyecto):
    _proyecto_obras(proyecto)
    sin_autor = proyecto / "10_docs" / "sin-autor.md"
    antes = sin_autor.read_text(encoding="utf-8")

    resultado = runner.invoke(
        app, ["review-works", "--unknown-only", "--dry-run"]
    )

    assert resultado.exit_code == 0, resultado.output
    assert "Anónimo" in resultado.output
    assert "La acción humana" not in resultado.output
    assert "Democracia" not in resultado.output
    assert sin_autor.read_text(encoding="utf-8") == antes


def test_export_csv_escribe_las_columnas_acordadas(runner, proyecto, tmp_path):
    _proyecto_obras(proyecto)
    destino = tmp_path / "obras.csv"

    resultado = runner.invoke(
        app, ["review-works", "--export-csv", str(destino)]
    )

    assert resultado.exit_code == 0, resultado.output
    assert "Exportadas 4 obras" in resultado.output
    filas = list(csv.reader(destino.read_text(encoding="utf-8").splitlines()))
    assert filas[0] == ["autor", "título", "id", "ruta"]
    assert len(filas) == 5
    autores = {fila[0] for fila in filas[1:]}
    assert autores == {"Ludwig von Mises", "Hans-Hermann Hoppe", "desconocido"}
    sin_autor = next(fila for fila in filas[1:] if fila[2] == "sin-autor")
    assert sin_autor[0] == "desconocido"
    assert sin_autor[1] == "Anónimo"


def test_asignacion_interactiva_actualiza_el_frontmatter(runner, proyecto):
    _proyecto_obras(proyecto)
    sin_autor = proyecto / "10_docs" / "sin-autor.md"

    resultado = runner.invoke(
        app,
        ["review-works", "--unknown-only"],
        input="2\n1\nMurray N. Rothbard\n",
    )

    assert resultado.exit_code == 0, resultado.output
    assert "Autor asignado:" in resultado.output
    assert "Murray N. Rothbard" in resultado.output
    assert leer_metadatos(proyecto, "sin-autor").autor == ["Murray N. Rothbard"]
    _, cuerpo = leer_documento(proyecto, "sin-autor")
    assert "Cuerpo del documento." in cuerpo
    assert "autor:" in sin_autor.read_text(encoding="utf-8")


def test_autor_en_blanco_cancela_la_asignacion(runner, proyecto):
    _proyecto_obras(proyecto)
    sin_autor = proyecto / "10_docs" / "sin-autor.md"
    antes = sin_autor.read_text(encoding="utf-8")

    resultado = runner.invoke(
        app,
        ["review-works", "--unknown-only"],
        input="2\n1\n\n5\n",
    )

    assert resultado.exit_code == 0, resultado.output
    assert "Asignación cancelada." in resultado.output
    assert "Corregir autor de todas las obras de este grupo" not in resultado.output
    assert sin_autor.read_text(encoding="utf-8") == antes
    assert leer_metadatos(proyecto, "sin-autor").autor is None


def test_opcion_asignar_solo_aparece_si_hay_obras_sin_autor(runner, proyecto):
    _escribir_doc(
        proyecto / "00_inbox",
        "La acción humana",
        "mises-1",
        ["Ludwig von Mises"],
    )

    resultado = runner.invoke(app, ["review-works"], input="5\n")

    assert resultado.exit_code == 0, resultado.output
    assert "Asignar autor a una obra sin autor (?)" not in resultado.output
    assert "Corregir autor de todas las obras de este grupo" in resultado.output
    assert "Saltar este autor" in resultado.output


def test_correccion_de_grupo_aplica_a_todas_las_obras(runner, proyecto):
    _proyecto_obras(proyecto)

    resultado = runner.invoke(
        app,
        ["review-works", "--author", "mises"],
        input="3\nMiguel Anxo Bastos\n",
    )

    assert resultado.exit_code == 0, resultado.output
    assert "✓ 2 obras actualizadas" in resultado.output
    assert leer_metadatos(proyecto, "mises-1").autor == ["Miguel Anxo Bastos"]
    assert leer_metadatos(proyecto, "mises-2").autor == ["Miguel Anxo Bastos"]
    for doc_id in ("mises-1", "mises-2"):
        _, cuerpo = leer_documento(proyecto, doc_id)
        assert "Cuerpo del documento." in cuerpo


def test_correccion_en_grupo_persistente_repinta_el_menu(runner, proyecto):
    _escribir_doc(
        proyecto / "00_inbox",
        "La acción humana",
        "mises-1",
        ["Ludwig von Mises"],
    )
    _escribir_doc(
        proyecto / "00_inbox", "Burocracia", "mises-2", ["Ludwig Mises"]
    )

    resultado = runner.invoke(
        app, ["review-works"], input="3\nLudwig Mises\n5\n"
    )

    assert resultado.exit_code == 0, resultado.output
    assert "✓ 2 obras actualizadas" in resultado.output
    # El autor nuevo normaliza a la misma clave: el grupo sigue existiendo y
    # se repinta antes de salir con la opción 5.
    assert resultado.output.count("(2 obras)") == 2
    assert leer_metadatos(proyecto, "mises-1").autor == ["Ludwig Mises"]
    assert leer_metadatos(proyecto, "mises-2").autor == ["Ludwig Mises"]


def test_proyecto_no_inicializado_falla_con_oc_init(runner, sin_proyecto):
    resultado = runner.invoke(app, ["review-works", "--dry-run"])

    assert resultado.exit_code == 2
    assert "oc init" in resultado.output
    assert "Error:" in resultado.output
