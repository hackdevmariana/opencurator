"""CLI tests for ``oc export profiles`` / ``oc import profiles``.

Spec: openspec/changes/2026-12-14-add-profile-packaging/specs/cli-layer/spec.md
"""

from __future__ import annotations

import io
import json
import tarfile
from pathlib import Path

import pytest
import yaml
from typer.testing import CliRunner

from cli.main import app
from core.generation.packaging import empaquetar_perfiles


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
    obras: list[dict] | None = None,
    referencias: list[str] | None = None,
    resumen: str = "Resumen.",
) -> Path:
    datos: dict = {
        "entidad": entidad,
        "generado": "2026-01-01T00:00:00Z",
        "obras": obras or [],
    }
    if variantes:
        datos["variantes"] = variantes
    frontmatter = yaml.safe_dump(datos, sort_keys=False, allow_unicode=True)
    refs = "\n".join(referencias or ["- [Doc](../../10_docs/doc.md) · 1 mención"])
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


def _paquete(tmp_path: Path, perfiles: list[tuple[str, str, str]]) -> Path:
    """Crea paquete desde (slug, entidad, contenido_md)."""
    src = tmp_path / "src"
    rutas = []
    for slug, _entidad, contenido in perfiles:
        ruta = src / f"{slug}.md"
        ruta.parent.mkdir(parents=True, exist_ok=True)
        ruta.write_text(contenido, encoding="utf-8")
        rutas.append(ruta)
    out = tmp_path / "paquete.tar.gz"
    empaquetar_perfiles(rutas, out, strip_refs=False)
    return out


def _contenido(entidad: str, variantes=None, obras=None, referencias=None, resumen="Resumen."):
    refs = "\n".join(referencias or ["- [Doc](../../10_docs/doc.md) · 1 mención"])
    datos = {"entidad": entidad, "generado": "2026-01-01T00:00:00Z", "obras": obras or []}
    if variantes:
        datos["variantes"] = variantes
    fm = yaml.safe_dump(datos, sort_keys=False, allow_unicode=True)
    return (
        f"---\n{fm}---\n\n# Perfil: {entidad}\n\n## Resumen\n\n{resumen}\n\n"
        f"## Ideas clave / Contribuciones\n\nUna idea.\n\n## Obras mencionadas\n\n"
        f"Una obra.\n\n## Referencias\n\n{refs}\n"
    )


# --- export ---------------------------------------------------------------


def test_export_nombres_crea_paquete_por_defecto(proyecto, runner):
    _escribir_perfil(_perfiles(proyecto), "ludwig-von-mises", "Ludwig von Mises")

    resultado = runner.invoke(app, ["export", "profiles", "Ludwig von Mises"])

    assert resultado.exit_code == 0, resultado.output
    assert "✓ 1 perfiles exportados a _export/perfiles.tar.gz" in resultado.output
    paquete = proyecto / "_export" / "perfiles.tar.gz"
    assert paquete.exists()
    with tarfile.open(paquete, "r:gz") as tar:
        nombres = sorted(m.name for m in tar.getmembers())
        assert "manifest.json" in nombres
        assert "ludwig-von-mises.md" in nombres


def test_export_all_empaqueta_todos(proyecto, runner):
    _escribir_perfil(_perfiles(proyecto), "mises", "Ludwig von Mises")
    _escribir_perfil(_perfiles(proyecto), "rothbard", "Murray Rothbard")

    resultado = runner.invoke(app, ["export", "profiles", "--all"])

    assert resultado.exit_code == 0, resultado.output
    paquete = proyecto / "_export" / "perfiles.tar.gz"
    with tarfile.open(paquete, "r:gz") as tar:
        manifest = json.loads(tar.extractfile("manifest.json").read())
    assert len(manifest["perfiles"]) == 2
    assert manifest["fecha_creacion"]


def test_export_strip_references_vacia_seccion(proyecto, runner):
    _escribir_perfil(_perfiles(proyecto), "mises", "Ludwig von Mises",
                     referencias=["- [Doc local](../../10_docs/doc.md) · 3 menciones"])

    resultado = runner.invoke(
        app, ["export", "profiles", "Ludwig von Mises", "--strip-references"]
    )

    assert resultado.exit_code == 0, resultado.output
    assert "referencias vaciadas" in resultado.output
    with tarfile.open(proyecto / "_export" / "perfiles.tar.gz", "r:gz") as tar:
        contenido = tar.extractfile("mises.md").read().decode("utf-8")
    assert "Doc local" not in contenido
    assert "_(Las referencias se generarán al ejecutar oc enrich-profiles en esta wiki)_" in contenido
    assert "## Resumen" in contenido
    # fuente intacta
    fuente = (_perfiles(proyecto) / "mises.md").read_text(encoding="utf-8")
    assert "Doc local" in fuente


def test_export_nombre_inexistente_exit_2_sin_paquete(proyecto, runner):
    resultado = runner.invoke(app, ["export", "profiles", "Entidad Fantasma"])

    assert resultado.exit_code == 2
    assert "No se encontró el perfil 'Entidad Fantasma'" in resultado.output
    assert not (proyecto / "_export" / "perfiles.tar.gz").exists()


def test_export_sin_seleccion_exit_2(proyecto, runner):
    resultado = runner.invoke(app, ["export", "profiles"])

    assert resultado.exit_code == 2
    assert "Debes indicar entidades o usar --all" in resultado.output


def test_export_all_vacio_amarillo_exit_0(proyecto, runner):
    resultado = runner.invoke(app, ["export", "profiles", "--all"])

    assert resultado.exit_code == 0
    assert "No hay perfiles para exportar" in resultado.output
    assert not (proyecto / "_export" / "perfiles.tar.gz").exists()


def test_export_sin_init_exit_2(tmp_path, runner, monkeypatch):
    monkeypatch.chdir(tmp_path)
    resultado = runner.invoke(app, ["export", "profiles", "--all"])
    assert resultado.exit_code == 2
    assert "oc init" in resultado.output


def test_export_sin_config_yaml_funciona(proyecto, runner):
    _escribir_perfil(_perfiles(proyecto), "mises", "Ludwig von Mises")
    # no config.yaml
    assert not (proyecto / "config.yaml").exists()
    resultado = runner.invoke(app, ["export", "profiles", "--all"])
    assert resultado.exit_code == 0, resultado.output


# --- import ---------------------------------------------------------------


def test_import_nuevos_perfiles(proyecto, runner, tmp_path):
    paquete = _paquete(
        tmp_path,
        [("mises", "Ludwig von Mises", _contenido("Ludwig von Mises")),
         ("rothbard", "Murray Rothbard", _contenido("Murray Rothbard"))],
    )

    resultado = runner.invoke(app, ["import", "profiles", str(paquete)])

    assert resultado.exit_code == 0, resultado.output
    assert "✓ Importados: 2 nuevos · 0 fusionados" in resultado.output
    assert (_perfiles(proyecto) / "mises.md").exists()
    assert (_perfiles(proyecto) / "rothbard.md").exists()


def test_import_merge_sin_sobrescribir(proyecto, runner, tmp_path):
    _escribir_perfil(
        _perfiles(proyecto), "mises", "Ludwig von Mises",
        variantes=["Mises"],
        obras=[{"titulo": "Human Action", "origen": "manual"}],
        referencias=["- [Local](../../10_docs/local.md) · 2 menciones"],
        resumen="Resumen local curado.",
    )
    paquete = _paquete(
        tmp_path,
        [("mises", "Ludwig von Mises", _contenido(
            "Ludwig von Mises",
            variantes=["Mises", "Ludwig Heinrich Edler von Mises"],
            obras=[{"titulo": "Human Action", "origen": "ia"},
                   {"titulo": "Theory and History", "origen": "ia"}],
            referencias=["- [Ajena](../../10_docs/ajena.md) · 1 mención"],
            resumen="Resumen entrante.",
        ))],
    )

    resultado = runner.invoke(app, ["import", "profiles", str(paquete)])

    assert resultado.exit_code == 0, resultado.output
    assert "0 nuevos · 1 fusionados" in resultado.output
    final = (_perfiles(proyecto) / "mises.md").read_text(encoding="utf-8")
    assert "Resumen local curado." in final
    assert "Local" in final
    assert "Ajena" not in final
    assert "Ludwig Heinrich Edler von Mises" in final
    assert final.count("titulo: Human Action") == 1
    assert "origen: manual" in final
    assert "Theory and History" in final


def test_import_paquete_invalido_exit_2(proyecto, runner, tmp_path):
    malo = tmp_path / "malo.tar.gz"
    with tarfile.open(malo, "w:gz") as tar:
        datos = b"hola"
        info = tarfile.TarInfo("x.md")
        info.size = len(datos)
        tar.addfile(info, io.BytesIO(datos))
    # no manifest

    resultado = runner.invoke(app, ["import", "profiles", str(malo)])

    assert resultado.exit_code == 2
    assert "Error" in resultado.output
    assert not list(_perfiles(proyecto).glob("*.md"))


def test_import_sin_init_exit_2(tmp_path, runner, monkeypatch):
    monkeypatch.chdir(tmp_path)
    paquete = tmp_path / "p.tar.gz"
    paquete.write_bytes(b"x")
    resultado = runner.invoke(app, ["import", "profiles", str(paquete)])
    assert resultado.exit_code == 2
    assert "oc init" in resultado.output


def test_import_sin_config_yaml_exit_0(proyecto, runner, tmp_path):
    paquete = _paquete(
        tmp_path,
        [("mises", "Ludwig von Mises", _contenido("Ludwig von Mises"))],
    )
    assert not (proyecto / "config.yaml").exists()

    resultado = runner.invoke(app, ["import", "profiles", str(paquete)])

    assert resultado.exit_code == 0, resultado.output


def test_import_todo_identico_amarillo_exit_0(proyecto, runner, tmp_path):
    contenido = _contenido("Ludwig von Mises")
    _escribir_perfil(_perfiles(proyecto), "mises", "Ludwig von Mises")
    # make local identical to package content by writing same
    (_perfiles(proyecto) / "mises.md").write_text(contenido, encoding="utf-8")
    paquete = _paquete(tmp_path, [("mises", "Ludwig von Mises", contenido)])

    resultado = runner.invoke(app, ["import", "profiles", str(paquete)])

    assert resultado.exit_code == 0
    assert "No hay perfiles nuevos que importar." in resultado.output
