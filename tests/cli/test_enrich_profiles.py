"""Tests for ``oc enrich-profiles``.

Spec: openspec/changes/2026-12-14-add-enrich-profiles-command/specs/cli-layer/spec.md
"""

from pathlib import Path

import pytest
import yaml
from typer.testing import CliRunner

from cli.main import app
from core.ingestion.assembler import ensamblar_documento
from schemas.documento import DocumentoMetadata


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


def _escribir_documento(
    proyecto: Path,
    carpeta: str,
    nombre: str,
    titulo: str,
    cuerpo: str,
) -> Path:
    doc = ensamblar_documento(
        cuerpo,
        {
            "titulo": titulo,
            "tags": [],
            "conceptos": [],
            "resumen": "Resumen del documento.",
        },
        {
            "id": DocumentoMetadata.generar_id(titulo),
            "tipo": "pdf",
            "archivo_original": "origen.pdf",
        },
    )
    directorio = proyecto / carpeta
    directorio.mkdir(parents=True, exist_ok=True)
    ruta = directorio / nombre
    ruta.write_text(doc.to_markdown(cuerpo), encoding="utf-8")
    return ruta


def _perfiles(proyecto: Path) -> Path:
    return proyecto / "_meta" / "perfiles"


# --- Dry-run y aplicación ---------------------------------------------------


def test_dry_run_lista_cambios_y_sale_con_1(proyecto, runner):
    _escribir_documento(
        proyecto, "10_docs", "a.md", "Documento A", "Mises escribió."
    )
    perfil = _escribir_perfil(
        _perfiles(proyecto),
        "ludwig_von_mises",
        "Ludwig von Mises",
        variantes=["Mises"],
    )
    antes = perfil.read_bytes()

    resultado = runner.invoke(app, ["enrich-profiles"])

    assert resultado.exit_code == 1
    assert (
        "Perfil Ludwig von Mises: se añadiría 1 referencia" in resultado.output
    )
    assert "Para aplicar:" in resultado.output
    assert "oc enrich-profiles --apply" in resultado.output
    assert perfil.read_bytes() == antes


def test_apply_escribe_referencias_y_resumen(proyecto, runner):
    _escribir_documento(
        proyecto, "10_docs", "a.md", "Documento A", "Mises escribió."
    )
    perfil = _escribir_perfil(
        _perfiles(proyecto),
        "ludwig_von_mises",
        "Ludwig von Mises",
        variantes=["Mises"],
    )

    resultado = runner.invoke(app, ["enrich-profiles", "--apply"])

    assert resultado.exit_code == 0
    assert (
        "✓ Perfil Ludwig von Mises: 1 añadidas · 0 actualizadas"
        in resultado.output
    )
    assert (
        "Referencias actualizadas: 1 perfiles · 1 añadidas · 0 actualizadas"
        in resultado.output
    )
    assert (
        "- [Documento A](../../10_docs/a.md) · 1 mención"
        in perfil.read_text(encoding="utf-8")
    )


def test_apply_es_idempotente(proyecto, runner):
    _escribir_documento(
        proyecto, "10_docs", "a.md", "Documento A", "Mises escribió."
    )
    perfil = _escribir_perfil(
        _perfiles(proyecto), "mises", "Ludwig von Mises", variantes=["Mises"]
    )

    assert runner.invoke(app, ["enrich-profiles", "--apply"]).exit_code == 0
    escrito = perfil.read_bytes()
    resultado = runner.invoke(app, ["enrich-profiles", "--apply"])

    assert resultado.exit_code == 0
    assert "No hay referencias por añadir o actualizar." in resultado.output
    assert perfil.read_bytes() == escrito


def test_no_necesita_config_yaml(proyecto, runner):
    _escribir_documento(
        proyecto, "10_docs", "a.md", "Documento A", "Mises escribió."
    )
    _escribir_perfil(
        _perfiles(proyecto), "mises", "Ludwig von Mises", variantes=["Mises"]
    )

    assert not (proyecto / "config.yaml").exists()
    resultado = runner.invoke(app, ["enrich-profiles", "--apply"])

    assert resultado.exit_code == 0


def test_varios_perfiles_se_actualizan(proyecto, runner):
    _escribir_documento(
        proyecto, "10_docs", "a.md", "Documento A", "Mises escribió."
    )
    _escribir_documento(
        proyecto, "10_docs", "b.md", "Documento B", "Rothbard escribió."
    )
    mises = _escribir_perfil(
        _perfiles(proyecto), "mises", "Ludwig von Mises", variantes=["Mises"]
    )
    rothbard = _escribir_perfil(
        _perfiles(proyecto),
        "rothbard",
        "Murray Rothbard",
        variantes=["Rothbard"],
    )

    resultado = runner.invoke(app, ["enrich-profiles", "--apply"])

    assert resultado.exit_code == 0
    assert (
        "Referencias actualizadas: 2 perfiles · 2 añadidas · 0 actualizadas"
        in resultado.output
    )
    assert "Documento A" in mises.read_text(encoding="utf-8")
    assert "Documento B" in rothbard.read_text(encoding="utf-8")


# --- Avisos y errores -------------------------------------------------------


def test_sin_meta_sugiere_init(tmp_path, runner, monkeypatch):
    monkeypatch.chdir(tmp_path)

    resultado = runner.invoke(app, ["enrich-profiles"])

    assert resultado.exit_code == 2
    assert "Error:" in resultado.output
    assert "oc init" in resultado.output


def test_sin_perfiles_sale_con_0(proyecto, runner):
    resultado = runner.invoke(app, ["enrich-profiles"])

    assert resultado.exit_code == 0
    assert "No se encontraron perfiles" in resultado.output


def test_perfil_ilegible_avisa_y_continua(proyecto, runner):
    _escribir_documento(
        proyecto, "10_docs", "a.md", "Documento A", "Mises escribió."
    )
    perfil = _escribir_perfil(
        _perfiles(proyecto), "mises", "Ludwig von Mises", variantes=["Mises"]
    )
    (_perfiles(proyecto) / "roto.md").write_text(
        "sin frontmatter\n", encoding="utf-8"
    )

    resultado = runner.invoke(app, ["enrich-profiles", "--apply"])

    assert resultado.exit_code == 0
    assert "No se pudo leer roto.md" in resultado.output
    assert "Documento A" in perfil.read_text(encoding="utf-8")


def test_documento_invalido_avisa_y_continua(proyecto, runner):
    _escribir_documento(
        proyecto, "10_docs", "a.md", "Documento A", "Mises escribió."
    )
    (proyecto / "00_inbox").mkdir()
    (proyecto / "00_inbox" / "roto.md").write_text(
        "sin frontmatter\n", encoding="utf-8"
    )
    perfil = _escribir_perfil(
        _perfiles(proyecto), "mises", "Ludwig von Mises", variantes=["Mises"]
    )

    resultado = runner.invoke(app, ["enrich-profiles", "--apply"])

    assert resultado.exit_code == 0
    assert "Omitido:" in resultado.output
    assert "roto.md" in resultado.output
    assert "Documento A" in perfil.read_text(encoding="utf-8")
