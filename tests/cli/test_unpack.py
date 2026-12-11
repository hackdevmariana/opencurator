"""Tests for ``oc unpack``.

Spec: openspec/changes/2026-12-11-add-unpack-command/specs/cli-layer/spec.md
"""

import zipfile
from pathlib import Path

import pytest
from typer.testing import CliRunner

import cli.main
from cli.main import app


@pytest.fixture
def runner() -> CliRunner:
    return CliRunner()


@pytest.fixture(autouse=True)
def _columnas(monkeypatch):
    monkeypatch.setenv("COLUMNS", "200")


@pytest.fixture
def directorio(tmp_path: Path, monkeypatch) -> Path:
    monkeypatch.chdir(tmp_path)
    return tmp_path


def _crear_zip(ruta: Path, miembros: dict[str, str]) -> None:
    with zipfile.ZipFile(ruta, "w") as comprimido:
        for nombre, contenido in miembros.items():
            comprimido.writestr(nombre, contenido)


def test_descomprime_zip_preservando_estructura(runner, directorio):
    _crear_zip(directorio / "fuentes.zip", {"sub/documento.md": "# Doc"})

    resultado = runner.invoke(app, ["unpack"])

    assert resultado.exit_code == 0, resultado.output
    assert "✓ 1 archivos ZIP descomprimidos en ." in resultado.output
    assert (directorio / "sub" / "documento.md").read_text(
        encoding="utf-8"
    ) == "# Doc"


def test_acepta_directorio_como_argumento(runner, directorio):
    datos = directorio / "datos"
    datos.mkdir()
    _crear_zip(datos / "fuentes.zip", {"hola.txt": "hola"})

    resultado = runner.invoke(app, ["unpack", "datos"])

    assert resultado.exit_code == 0, resultado.output
    assert "✓ 1 archivos ZIP descomprimidos en datos" in resultado.output
    assert (datos / "hola.txt").read_text(encoding="utf-8") == "hola"


def test_no_sobrescribe_archivos_existentes(runner, directorio):
    (directorio / "a.txt").write_text("original", encoding="utf-8")
    _crear_zip(directorio / "fuentes.zip", {"a.txt": "nuevo"})

    resultado = runner.invoke(app, ["unpack"])

    assert resultado.exit_code == 0, resultado.output
    assert "✓ 1 archivos ZIP descomprimidos" in resultado.output
    assert (directorio / "a.txt").read_text(encoding="utf-8") == "original"


def test_detecta_extension_en_mayusculas(runner, directorio):
    _crear_zip(directorio / "Fuentes.ZIP", {"hola.txt": "hola"})

    resultado = runner.invoke(app, ["unpack"])

    assert resultado.exit_code == 0, resultado.output
    assert "✓ 1 archivos ZIP descomprimidos" in resultado.output
    assert (directorio / "hola.txt").read_text(encoding="utf-8") == "hola"


def test_ignora_zips_anidados(runner, directorio):
    anidado = directorio / "sub"
    anidado.mkdir()
    _crear_zip(anidado / "anidado.zip", {"dentro.txt": "dentro"})

    resultado = runner.invoke(app, ["unpack"])

    assert resultado.exit_code == 0, resultado.output
    assert "No se encontraron archivos ZIP" in resultado.output
    assert not (anidado / "dentro.txt").exists()


def test_sin_zips_es_amarillo_y_exit_0(runner, directorio):
    resultado = runner.invoke(app, ["unpack"])

    assert resultado.exit_code == 0, resultado.output
    assert "No se encontraron archivos ZIP" in resultado.output


def test_multiples_zips_en_orden_por_nombre(runner, directorio):
    _crear_zip(directorio / "b.zip", {"compartido.txt": "de b"})
    _crear_zip(directorio / "a.zip", {"compartido.txt": "de a"})

    resultado = runner.invoke(app, ["unpack"])

    assert resultado.exit_code == 0, resultado.output
    assert "✓ 2 archivos ZIP descomprimidos" in resultado.output
    # a.zip se procesa primero: b.zip no sobrescribe su miembro
    assert (directorio / "compartido.txt").read_text(
        encoding="utf-8"
    ) == "de a"


def test_directorio_inexistente_exit_2(runner, directorio):
    resultado = runner.invoke(app, ["unpack", "no-existe"])

    assert resultado.exit_code == 2, resultado.output
    assert "Error:" in resultado.output
    assert "no-existe" in resultado.output


def test_archivo_corrupto_exit_2(runner, directorio):
    (directorio / "roto.zip").write_bytes(b"no soy un zip")

    resultado = runner.invoke(app, ["unpack"])

    assert resultado.exit_code == 2, resultado.output
    assert "Error:" in resultado.output
    assert "roto.zip" in resultado.output


def test_rechaza_miembros_que_escapan_del_directorio(runner, directorio):
    _crear_zip(directorio / "fuentes.zip", {"../fuera.txt": "fuera"})

    resultado = runner.invoke(app, ["unpack"])

    assert resultado.exit_code == 2, resultado.output
    assert "Error:" in resultado.output
    assert "fuentes.zip" in resultado.output
    assert not (directorio.parent / "fuera.txt").exists()


def test_no_carga_config_ni_llm_ni_requiere_proyecto(
    runner, directorio, monkeypatch
):
    _crear_zip(directorio / "fuentes.zip", {"hola.txt": "hola"})

    def _fallar(*args, **kwargs):
        raise AssertionError("unpack no debe cargar config ni LLM")

    monkeypatch.setattr(cli.main, "load_config", _fallar)
    monkeypatch.setattr(cli.main, "crear_llm", _fallar)

    resultado = runner.invoke(app, ["unpack"])

    assert resultado.exit_code == 0, resultado.output
    assert (directorio / "hola.txt").read_text(encoding="utf-8") == "hola"
