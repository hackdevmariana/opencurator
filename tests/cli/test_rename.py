"""Tests for ``oc rename``.

Spec: openspec/changes/add-cli-rename/specs/cli-layer/spec.md
"""

from pathlib import Path

import pytest
from typer.testing import CliRunner

from cli.main import app
from cli.rename import normalizar_nombre, planificar


@pytest.fixture
def runner() -> CliRunner:
    return CliRunner()


@pytest.fixture(autouse=True)
def _columnas(monkeypatch):
    monkeypatch.setenv("COLUMNS", "200")


@pytest.mark.parametrize(
    ("antes", "despues"),
    [
        ("archivo (1).pdf", "archivo_1.pdf"),
        ("Nombre del libro - Autor.pdf", "Nombre_del_libro_-_Autor.pdf"),
        ("Socialismo cálculo económico.pdf", "Socialismo_cálculo_económico.pdf"),
        ("archivo  nombre.pdf", "archivo__nombre.pdf"),
        ("---archivo---.pdf", "archivo.pdf"),
        ("Mi [documento] (final).pdf", "Mi_documento_final.pdf"),
    ],
)
def test_ejemplos_de_normalizacion(tmp_path: Path, antes, despues):
    archivo = tmp_path / antes
    archivo.write_text("contenido", encoding="utf-8")

    cambios = planificar(archivo, all_files=False)

    assert [(origen.name, destino.name) for origen, destino in cambios] == [
        (antes, despues)
    ]


def test_normalizar_conserva_tildes_y_mayusculas():
    assert normalizar_nombre("ÁÉÍÓÚ ñandú Ñandú") == "ÁÉÍÓÚ_ñandú_Ñandú"


def test_normalizar_recorta_todos_los_guiones_de_los_extremos():
    assert normalizar_nombre("_-_-archivo-_-_") == "archivo"


def test_dry_run_no_modifica_archivos(runner, tmp_path: Path):
    archivo = tmp_path / "archivo (1).pdf"
    archivo.write_text("contenido", encoding="utf-8")

    resultado = runner.invoke(app, ["rename", "--dry-run", str(archivo)])

    assert resultado.exit_code == 0
    assert archivo.exists()
    assert not (tmp_path / "archivo_1.pdf").exists()
    assert "archivo_1.pdf" in resultado.output


def test_yes_salta_la_confirmacion(runner, tmp_path: Path):
    archivo = tmp_path / "archivo (1).pdf"
    archivo.write_text("contenido", encoding="utf-8")

    resultado = runner.invoke(app, ["rename", "--yes", str(archivo)])

    assert resultado.exit_code == 0
    assert (tmp_path / "archivo_1.pdf").exists()
    assert not archivo.exists()


def test_tabla_muestra_corchetes_sin_markup(runner, tmp_path: Path):
    archivo = tmp_path / "Mi [documento] (final).pdf"
    archivo.write_text("contenido", encoding="utf-8")

    resultado = runner.invoke(app, ["rename", "--dry-run", str(archivo)])

    assert resultado.exit_code == 0
    assert "Mi [documento] (final).pdf" in resultado.output


def test_sin_yes_pide_confirmacion_y_cancelar_no_renombra(runner, tmp_path: Path):
    archivo = tmp_path / "archivo (1).pdf"
    archivo.write_text("contenido", encoding="utf-8")

    resultado = runner.invoke(app, ["rename", str(archivo)], input="n\n")

    assert resultado.exit_code == 0
    assert archivo.exists()
    assert "Cancelado" in resultado.output


def test_sin_yes_confirmar_renombra(runner, tmp_path: Path):
    archivo = tmp_path / "archivo (1).pdf"
    archivo.write_text("contenido", encoding="utf-8")

    resultado = runner.invoke(app, ["rename", str(archivo)], input="y\n")

    assert resultado.exit_code == 0
    assert (tmp_path / "archivo_1.pdf").exists()


def test_colision_en_el_lote_genera_sufijos_numericos(runner, tmp_path: Path):
    (tmp_path / "a (1).pdf").write_text("A", encoding="utf-8")
    (tmp_path / "a 1.pdf").write_text("B", encoding="utf-8")

    resultado = runner.invoke(app, ["rename", "--yes", str(tmp_path)])

    assert resultado.exit_code == 0
    assert (tmp_path / "a_1.pdf").read_text(encoding="utf-8") == "A"
    assert (tmp_path / "a_1-1.pdf").read_text(encoding="utf-8") == "B"


def test_colision_con_archivo_existente_fuera_del_lote(runner, tmp_path: Path):
    (tmp_path / "a_b.pdf").write_text("EXISTENTE", encoding="utf-8")
    (tmp_path / "a b.pdf").write_text("NUEVO", encoding="utf-8")

    resultado = runner.invoke(app, ["rename", "--yes", str(tmp_path)])

    assert resultado.exit_code == 0
    assert (tmp_path / "a_b.pdf").read_text(encoding="utf-8") == "EXISTENTE"
    assert (tmp_path / "a_b-1.pdf").read_text(encoding="utf-8") == "NUEVO"


def test_directorio_renombra_solo_pdfs(runner, tmp_path: Path):
    (tmp_path / "doc (1).pdf").write_text("P", encoding="utf-8")
    (tmp_path / "nota final.md").write_text("M", encoding="utf-8")
    (tmp_path / "config final.yaml").write_text("Y", encoding="utf-8")

    resultado = runner.invoke(app, ["rename", "--yes", str(tmp_path)])

    assert resultado.exit_code == 0
    assert (tmp_path / "doc_1.pdf").exists()
    assert (tmp_path / "nota final.md").exists()
    assert (tmp_path / "config final.yaml").exists()


def test_all_renombra_todo_menos_yaml_y_dotfiles(runner, tmp_path: Path):
    (tmp_path / "nota final.txt").write_text("T", encoding="utf-8")
    (tmp_path / "config final.yaml").write_text("Y", encoding="utf-8")
    (tmp_path / ".nota oculta.md").write_text("H", encoding="utf-8")

    resultado = runner.invoke(app, ["rename", "--all", "--yes", str(tmp_path)])

    assert resultado.exit_code == 0
    assert (tmp_path / "nota_final.txt").exists()
    assert (tmp_path / "config final.yaml").exists()
    assert (tmp_path / ".nota oculta.md").exists()


def test_archivos_limpios_cuentan_como_sin_cambios(runner, tmp_path: Path):
    (tmp_path / "limpio.pdf").write_text("L", encoding="utf-8")
    (tmp_path / "con espacio.pdf").write_text("E", encoding="utf-8")

    resultado = runner.invoke(app, ["rename", "--yes", str(tmp_path)])

    assert resultado.exit_code == 0
    assert "Sin cambios: 1" in resultado.output
    assert (tmp_path / "con_espacio.pdf").exists()


def test_yaml_individual_se_rechaza_con_exit_2(runner, tmp_path: Path):
    archivo = tmp_path / "config final.yaml"
    archivo.write_text("contenido", encoding="utf-8")

    resultado = runner.invoke(app, ["rename", "--yes", str(archivo)])

    assert resultado.exit_code == 2
    assert archivo.exists()
    assert "YAML" in resultado.output
    assert "Traceback" not in resultado.output


def test_ruta_inexistente_exit_2_sin_traceback(runner, tmp_path: Path):
    resultado = runner.invoke(app, ["rename", str(tmp_path / "no-existe")])

    assert resultado.exit_code == 2
    assert "Traceback" not in resultado.output
