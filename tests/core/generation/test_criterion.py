"""Tests for ``core.generation.criterion``.

Spec: openspec/changes/2026-12-10-add-criterion-document-type/specs/core-generation/spec.md
Spec: openspec/changes/2026-12-10-add-criterion-document-type/specs/core-query/spec.md
"""

from dataclasses import FrozenInstanceError
from pathlib import Path

import pytest

from core.generation.criterion import (
    NIVEL_TITULOS,
    ResumenCriterio,
    crear_criterio,
    listar_criterios,
    renderizar_criterio,
)
from schemas.documento import DocumentoMetadata


@pytest.fixture
def proyecto(tmp_path: Path) -> Path:
    (tmp_path / "00_inbox").mkdir()
    (tmp_path / "10_docs").mkdir()
    (tmp_path / "_meta").mkdir()
    return tmp_path


# --- renderizar_criterio ---------------------------------------------------


def test_rendered_criterion_has_valid_frontmatter():
    texto = renderizar_criterio(
        "Preferir fuentes primarias",
        "preferencia",
        ambito="personal",
        descripcion="Cito siempre que pueda.",
    )

    metadata = DocumentoMetadata.desde_markdown(texto)

    assert metadata.tipo == "criterio"
    assert metadata.id == "preferir-fuentes-primarias"
    assert metadata.nivel == "preferencia"
    assert metadata.ambito == "personal"
    assert metadata.fecha_decision is not None
    assert metadata.revision.estado == "borrador"
    assert metadata.fuentes[0].id == "criterio-manual"
    assert metadata.fuentes[0].tipo == "manual"


@pytest.mark.parametrize("nivel", list(NIVEL_TITULOS))
def test_each_level_renders_its_own_section(nivel: str):
    texto = renderizar_criterio("Un criterio", nivel)

    assert f"## {NIVEL_TITULOS[nivel]}" in texto
    assert "## Motivación" in texto
    assert "## Alternativas descartadas" in texto
    for otro, titulo in NIVEL_TITULOS.items():
        if otro != nivel:
            assert f"## {titulo}\n" not in texto


def test_description_heads_the_level_section():
    texto = renderizar_criterio(
        "Un criterio", "obligacion", descripcion="Nunca cites de memoria."
    )

    seccion = texto.split("## Obligación", 1)[1]
    primer_parrafo = [linea for linea in seccion.splitlines() if linea.strip()][0]
    assert primer_parrafo == "Nunca cites de memoria."
    assert seccion.index("Nunca cites de memoria.") < seccion.index("## Motivación")


def test_invalid_level_is_rejected():
    with pytest.raises(ValueError) as exc:
        renderizar_criterio("Un criterio", "vital")
    assert "preferencia" in str(exc.value)


def test_rendering_does_not_write_any_file(proyecto: Path):
    renderizar_criterio("Un criterio", "preferencia")

    assert list((proyecto / "00_inbox").iterdir()) == []


# --- crear_criterio --------------------------------------------------------


def test_crear_criterio_writes_to_inbox(proyecto: Path):
    destino = crear_criterio(proyecto, "Preferir fuentes primarias", "preferencia")

    assert destino == proyecto / "00_inbox" / "preferir-fuentes-primarias.md"
    assert destino.exists()
    metadata = DocumentoMetadata.desde_markdown(
        destino.read_text(encoding="utf-8")
    )
    assert metadata.tipo == "criterio"


def test_crear_criterio_refuses_an_existing_stem_without_writing(proyecto: Path):
    destino = crear_criterio(proyecto, "Preferir fuentes primarias", "preferencia")
    antes = destino.read_bytes()

    with pytest.raises(ValueError) as exc:
        crear_criterio(proyecto, "Preferir fuentes primarias", "obligacion")

    assert "preferir-fuentes-primarias" in str(exc.value)
    assert destino.read_bytes() == antes
    assert len(list((proyecto / "00_inbox").glob("*.md"))) == 1


def test_crear_criterio_refuses_an_existing_stored_id(proyecto: Path):
    texto = renderizar_criterio("Preferir fuentes primarias", "preferencia")
    (proyecto / "00_inbox" / "otro-nombre.md").write_text(texto, encoding="utf-8")

    with pytest.raises(ValueError) as exc:
        crear_criterio(proyecto, "Preferir fuentes primarias", "obligacion")

    assert "preferir-fuentes-primarias" in str(exc.value)


def test_crear_criterio_requires_a_project(tmp_path: Path):
    with pytest.raises(FileNotFoundError, match="oc init"):
        crear_criterio(tmp_path, "Un criterio", "preferencia")


# --- listar_criterios ------------------------------------------------------


def test_listar_criterios_returns_all_in_document_order(proyecto: Path):
    crear_criterio(proyecto, "Preferencia uno", "preferencia")
    crear_criterio(proyecto, "Obligación uno", "obligacion")

    criterios = listar_criterios(proyecto)

    assert [c.id for c in criterios] == ["obligacion-uno", "preferencia-uno"]
    assert isinstance(criterios[0], ResumenCriterio)
    assert criterios[0].titulo == "Obligación uno"
    assert criterios[0].nivel == "obligacion"
    assert criterios[0].ambito is None
    assert criterios[0].ruta_relativa == "00_inbox/obligacion-uno.md"


def test_listar_criterios_filters_by_level(proyecto: Path):
    crear_criterio(proyecto, "Preferencia uno", "preferencia")
    crear_criterio(proyecto, "Obligación uno", "obligacion")
    crear_criterio(proyecto, "Obligación dos", "obligacion")

    criterios = listar_criterios(proyecto, nivel="obligacion")

    assert [c.id for c in criterios] == ["obligacion-dos", "obligacion-uno"]
    assert all(c.nivel == "obligacion" for c in criterios)


def test_listar_criterios_is_empty_without_criteria(proyecto: Path):
    assert listar_criterios(proyecto) == []


def test_resumen_criterio_is_frozen():
    resumen = ResumenCriterio(
        id="x", titulo="X", nivel="preferencia", ambito=None, ruta_relativa="x.md"
    )
    with pytest.raises(FrozenInstanceError):
        resumen.nivel = "obligacion"  # type: ignore[misc]
