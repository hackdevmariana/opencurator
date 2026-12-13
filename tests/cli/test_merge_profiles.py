"""Tests for ``oc merge-profiles``.

Spec: openspec/changes/2026-12-13-add-merge-profiles-command/specs/cli-layer/spec.md
"""

from pathlib import Path

import pytest
import yaml
from typer.testing import CliRunner

from cli.main import app


@pytest.fixture
def runner() -> CliRunner:
    return CliRunner()


@pytest.fixture(autouse=True)
def _columnas(monkeypatch):
    monkeypatch.setenv("COLUMNS", "200")


@pytest.fixture
def proyecto(tmp_path: Path, monkeypatch) -> Path:
    monkeypatch.chdir(tmp_path)
    (tmp_path / "_meta" / "perfiles").mkdir(parents=True)
    return tmp_path


def _escribir_perfil(
    directorio: Path,
    slug: str,
    entidad: str,
    variantes: list[str] | None = None,
    referencias: list[str] | None = None,
    resumen: str = "Resumen.",
) -> Path:
    datos: dict = {
        "entidad": entidad,
        "generado": "2026-01-01T00:00:00Z",
        "obras": [],
    }
    if variantes:
        datos["variantes"] = variantes
    frontmatter = yaml.safe_dump(datos, sort_keys=False, allow_unicode=True)
    refs = "\n".join(referencias or [])
    cuerpo = (
        f"# Perfil: {entidad}\n\n"
        "Generado automáticamente el 2026-01-01T00:00:00Z\n\n"
        "## Resumen\n\n"
        f"{resumen}\n\n"
        "## Ideas clave / Contribuciones\n\n"
        "Una idea.\n\n"
        "## Obras mencionadas\n\n"
        "Una obra.\n\n"
        "## Referencias\n\n"
        f"{refs}\n"
    )
    ruta = directorio / f"{slug}.md"
    ruta.write_text(f"---\n{frontmatter}---\n\n{cuerpo}", encoding="utf-8")
    return ruta


def _perfiles(proyecto: Path) -> Path:
    return proyecto / "_meta" / "perfiles"


def _duplicados(proyecto: Path) -> tuple[Path, Path]:
    mises = _escribir_perfil(
        _perfiles(proyecto), "mises", "Mises", variantes=["Mises"]
    )
    ludwig = _escribir_perfil(
        _perfiles(proyecto),
        "ludwig-von-mises",
        "Ludwig von Mises",
        variantes=["Ludwig von Mises", "Mises"],
    )
    return ludwig, mises


def test_dry_run_muestra_tabla_y_no_borra(runner, proyecto):
    ludwig, mises = _duplicados(proyecto)

    resultado = runner.invoke(app, ["merge-profiles"])

    assert resultado.exit_code == 1, resultado.output
    assert "Perfiles duplicados" in resultado.output
    assert "Mantener ludwig-von-mises.md" in resultado.output
    assert "Borrar mises.md" in resultado.output
    assert "oc merge-profiles --apply" in resultado.output
    assert ludwig.exists()
    assert mises.exists()


def test_apply_fusiona_y_borra_el_secundario(runner, proyecto):
    ludwig, mises = _duplicados(proyecto)
    referencia_a = "- [Doc A](../../00_inbox/a.md) (2 menciones)"
    referencia_b = "- [Doc B](../../10_docs/b.md) (1 mención)"
    _escribir_perfil(
        _perfiles(proyecto),
        "mises",
        "Mises",
        variantes=["Mises"],
        referencias=[referencia_a, referencia_b],
    )

    resultado = runner.invoke(app, ["merge-profiles", "--apply"])

    assert resultado.exit_code == 0, resultado.output
    assert ludwig.exists()
    assert not mises.exists()
    assert (
        "Fusiones aplicadas: 1 · Archivos eliminados: 1" in resultado.output
    )
    contenido = ludwig.read_text(encoding="utf-8")
    assert "00_inbox/a.md" in contenido
    assert "10_docs/b.md" in contenido


def test_sin_duplicados_exit_0(runner, proyecto):
    _escribir_perfil(_perfiles(proyecto), "mises", "Mises")
    _escribir_perfil(_perfiles(proyecto), "rothbard", "Murray Rothbard")

    resultado = runner.invoke(app, ["merge-profiles"])

    assert resultado.exit_code == 0, resultado.output
    assert "No se encontraron perfiles duplicados." in resultado.output


def test_sin_meta_exit_2(runner, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)

    resultado = runner.invoke(app, ["merge-profiles"])

    assert resultado.exit_code == 2, resultado.output
    assert "Error:" in resultado.output
    assert "oc init" in resultado.output


def test_perfil_corrupto_avisa_y_continua(runner, proyecto):
    (_perfiles(proyecto) / "roto.md").write_text("sin frontmatter\n", encoding="utf-8")
    _duplicados(proyecto)

    resultado = runner.invoke(app, ["merge-profiles"])

    assert resultado.exit_code == 1, resultado.output
    assert "No se pudo leer roto.md" in resultado.output
    assert "Perfiles duplicados" in resultado.output


def test_grupo_de_tres_deja_un_solo_perfil(runner, proyecto):
    _escribir_perfil(_perfiles(proyecto), "mises", "Mises", variantes=["Mises"])
    _escribir_perfil(
        _perfiles(proyecto), "ludwig-mises", "Ludwig Mises", variantes=["Mises"]
    )
    _escribir_perfil(
        _perfiles(proyecto),
        "ludwig-von-mises",
        "Ludwig von Mises",
        variantes=["Ludwig Mises"],
    )

    resultado = runner.invoke(app, ["merge-profiles", "--apply"])

    assert resultado.exit_code == 0, resultado.output
    assert (
        "Fusiones aplicadas: 1 · Archivos eliminados: 2" in resultado.output
    )
    restantes = sorted(ruta.name for ruta in _perfiles(proyecto).glob("*.md"))
    assert restantes == ["ludwig-von-mises.md"]


def test_no_requiere_config_yaml(runner, proyecto):
    _duplicados(proyecto)

    resultado = runner.invoke(app, ["merge-profiles"])

    assert resultado.exit_code == 1, resultado.output
    assert not (proyecto / "config.yaml").exists()
