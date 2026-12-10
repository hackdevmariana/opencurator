"""Tests for ``oc stats``.

Spec: openspec/changes/add-search-stats/specs/cli-layer/spec.md
"""

from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from typer.testing import CliRunner

from cli.main import app
from core.generation.glossary import (
    EntradaGlosario,
    PLACEHOLDER,
    renderizar_markdown,
)
from core.ingestion.assembler import ensamblar_documento
from schemas.revision import VigenciaMetadata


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
    (tmp_path / "_meta").mkdir()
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
    tags=None,
    conceptos=None,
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
        "Cuerpo del documento.",
        propuestos,
        {"id": "fuente-origen", "tipo": "pdf", "archivo_original": "origen.pdf"},
    )
    doc.id = doc_id
    directorio.mkdir(parents=True, exist_ok=True)
    destino = directorio / f"{doc_id}.md"
    destino.write_text(doc.to_markdown("Cuerpo del documento."), encoding="utf-8")
    return destino


def _escribir_glosario(proyecto: Path, cantidad: int = 2, placeholder: int = 1) -> None:
    entradas = [
        EntradaGlosario(
            clave=f"termino-{indice}",
            termino=f"Término {indice}",
            variantes=[],
            referencias=[],
            definicion=(
                PLACEHOLDER
                if indice == placeholder
                else f"Definición {indice} con texto suficiente."
            ),
        )
        for indice in range(1, cantidad + 1)
    ]
    (proyecto / "_meta" / "glosario.md").write_text(
        renderizar_markdown(
            entradas, generado_en=datetime(2026, 1, 1, tzinfo=timezone.utc)
        ),
        encoding="utf-8",
    )


def _escribir_perfil(proyecto: Path) -> None:
    perfiles = proyecto / "_meta" / "perfiles"
    perfiles.mkdir(parents=True, exist_ok=True)
    (perfiles / "murray-rothbard.md").write_text("# Perfil\n", encoding="utf-8")


def test_stats_renderiza_paneles_y_conteos_sin_config(runner, proyecto, monkeypatch):
    monkeypatch.setattr(
        "cli.main.load_config",
        lambda: pytest.fail("stats no debe leer config.yaml"),
    )
    monkeypatch.setattr(
        "cli.main.crear_llm",
        lambda config: pytest.fail("stats no debe usar el LLM"),
    )
    _escribir_doc(
        proyecto / "00_inbox",
        "Uno",
        "doc-uno",
        autor=["Murray N. Rothbard"],
        tags=["economia"],
        conceptos=["accion-humana"],
    )
    _escribir_doc(
        proyecto / "10_docs",
        "Dos",
        "doc-dos",
        autor=["Murray N. Rothbard"],
        tags=["economia"],
        conceptos=["accion-humana"],
    )
    _escribir_glosario(proyecto)
    _escribir_perfil(proyecto)

    resultado = runner.invoke(app, ["stats"])

    assert resultado.exit_code == 0, resultado.output
    for titulo in ("Documentos", "Autores", "Conceptos y tags", "Glosario y perfiles"):
        assert titulo in resultado.output
    assert "Total: 2" in resultado.output
    assert "Murray N. Rothbard" in resultado.output
    assert "economia" in resultado.output
    assert "accion-humana" in resultado.output
    assert "Términos: 2" in resultado.output
    assert "Definiciones placeholder: 1" in resultado.output
    assert "Perfiles: 1" in resultado.output
    for titulo in ("Por directorio", "Por estado", "Por tipo", "Conceptos", "Tags"):
        assert titulo in resultado.output
    assert "autor" in resultado.output.lower()


def test_stats_sin_glosario_avisa_y_continua(runner, proyecto):
    _escribir_doc(proyecto / "00_inbox", "Uno", "doc-uno")
    _escribir_perfil(proyecto)

    resultado = runner.invoke(app, ["stats"])

    assert resultado.exit_code == 0, resultado.output
    assert (
        "Aviso: no existe '_meta/glosario.md'; se omite el bloque del glosario."
        in resultado.output
    )
    assert "Perfiles: 1" in resultado.output
    assert "Glosario y perfiles" in resultado.output
    assert "Términos:" not in resultado.output
    assert "Definiciones placeholder:" not in resultado.output


def test_stats_proyecto_vacio_muestra_ceros(runner, proyecto):
    resultado = runner.invoke(app, ["stats"])

    assert resultado.exit_code == 0, resultado.output
    assert "Total: 0" in resultado.output
    assert "Perfiles: 0" in resultado.output
    assert "_meta/glosario.md" in resultado.output


def test_stats_sin_proyecto_falla(runner, sin_proyecto):
    resultado = runner.invoke(app, ["stats"])

    assert resultado.exit_code == 2
    assert "Error:" in resultado.output
    assert "oc init" in resultado.output


def test_stats_muestra_notas_totales(runner, proyecto):
    from core.query import añadir_nota

    _escribir_doc(proyecto / "00_inbox", "Alfa", "alfa")
    _escribir_doc(proyecto / "10_docs", "Beta", "beta")
    añadir_nota(proyecto, "alfa", "primera")
    añadir_nota(proyecto, "beta", "segunda")
    añadir_nota(proyecto, "beta", "tercera")

    resultado = runner.invoke(app, ["stats"])

    assert resultado.exit_code == 0, resultado.output
    assert "Notas totales: 3" in resultado.output


def test_stats_sin_relaciones_omite_la_tabla_por_tipo(runner, proyecto):
    _escribir_doc(proyecto / "00_inbox", "Alfa", "alfa")

    resultado = runner.invoke(app, ["stats"])

    assert resultado.exit_code == 0, resultado.output
    assert "Relaciones totales: 0" in resultado.output
    assert "Por tipo de relación" not in resultado.output


def test_stats_muestra_relaciones_totales_y_por_tipo(runner, proyecto):
    from core.query import añadir_relacion

    _escribir_doc(proyecto / "00_inbox", "Alfa", "alfa")
    _escribir_doc(proyecto / "10_docs", "Beta", "beta")
    _escribir_doc(proyecto / "10_docs", "Gamma", "gamma")
    añadir_relacion(proyecto, "alfa", "beta", "refuta")
    añadir_relacion(proyecto, "beta", "gamma", "refuta")
    añadir_relacion(proyecto, "beta", "alfa", "apoya")

    resultado = runner.invoke(app, ["stats"])

    assert resultado.exit_code == 0, resultado.output
    assert "Relaciones totales: 3" in resultado.output
    assert "Por tipo de relación" in resultado.output
    assert "refuta" in resultado.output
    assert "apoya" in resultado.output


def test_stats_sin_criterios_muestra_cero_y_omite_la_tabla(runner, proyecto):
    _escribir_doc(proyecto / "00_inbox", "Alfa", "alfa")

    resultado = runner.invoke(app, ["stats"])

    assert resultado.exit_code == 0, resultado.output
    assert "Criterios: 0" in resultado.output
    assert "Por nivel de criterio" not in resultado.output


def test_stats_tabla_criterios_se_renderiza_ordenada_ascendente(runner, proyecto):
    from core.generation.criterion import crear_criterio

    # ``criterios_por_nivel`` is ordered count descending (restriccion first),
    # so the rendering contract must sort by level ascending regardless of the
    # dict order.
    crear_criterio(proyecto, "Restricción uno", "restriccion")
    crear_criterio(proyecto, "Restricción dos", "restriccion")
    crear_criterio(proyecto, "Obligación uno", "obligacion")

    resultado = runner.invoke(app, ["stats"])

    assert resultado.exit_code == 0, resultado.output
    assert "Criterios: 3" in resultado.output
    assert "Por nivel de criterio" in resultado.output
    assert "obligacion" in resultado.output
    assert "restriccion" in resultado.output
    assert resultado.output.index("obligacion") < resultado.output.index(
        "restriccion"
    )


def _escribir_vencido(
    directorio: Path,
    titulo: str,
    doc_id: str,
    *,
    dias_desde_verificacion: int,
    nivel_confianza: str | None = None,
) -> Path:
    doc = ensamblar_documento(
        "Cuerpo del documento.",
        {"titulo": titulo, "tags": [], "conceptos": [], "resumen": "Resumen."},
        {"id": "fuente-origen", "tipo": "pdf", "archivo_original": "origen.pdf"},
    )
    doc.id = doc_id
    doc.vigencia = VigenciaMetadata(
        fecha_verificacion=(
            datetime.now(timezone.utc) - timedelta(days=dias_desde_verificacion)
        ),
        nivel_confianza=nivel_confianza,
    )
    directorio.mkdir(parents=True, exist_ok=True)
    destino = directorio / f"{doc_id}.md"
    destino.write_text(doc.to_markdown("Cuerpo del documento."), encoding="utf-8")
    return destino


def test_stats_muestra_vencidos_y_omite_tabla_sin_vencidos(runner, proyecto):
    _escribir_doc(proyecto / "00_inbox", "Alfa", "alfa")

    resultado = runner.invoke(app, ["stats"])

    assert resultado.exit_code == 0, resultado.output
    assert "Vencidos: 0" in resultado.output
    assert "Por nivel de confianza" not in resultado.output


def test_stats_muestra_tabla_por_nivel_de_confianza(runner, proyecto):
    _escribir_vencido(
        proyecto / "00_inbox",
        "Viejo alto",
        "viejo-alto",
        dias_desde_verificacion=200,
        nivel_confianza="alto",
    )
    _escribir_vencido(
        proyecto / "00_inbox",
        "Viejo medio",
        "viejo-medio",
        dias_desde_verificacion=190,
        nivel_confianza="medio",
    )
    _escribir_vencido(
        proyecto / "00_inbox",
        "Viejo sin verificar",
        "viejo-sin-verificar",
        dias_desde_verificacion=400,
    )

    resultado = runner.invoke(app, ["stats"])

    assert resultado.exit_code == 0, resultado.output
    assert "Vencidos: 3" in resultado.output
    assert "Por nivel de confianza" in resultado.output
    for nivel in ("alto", "medio", "sin_verificar"):
        assert nivel in resultado.output
    assert resultado.output.index("alto") < resultado.output.index("medio")
    assert resultado.output.index("medio") < resultado.output.index("sin_verificar")

