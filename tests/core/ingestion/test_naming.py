"""Tests for sugerir_id_desde_nombre.

Spec: openspec/changes/2026-12-13-fix-ingest-batch-and-quarantine/specs/core-ingestion/spec.md
"""

from pathlib import Path

from core.ingestion.naming import sugerir_id_desde_nombre


def test_stem_con_separador_devuelve_id_normalizado():
    assert sugerir_id_desde_nombre(Path("Autor__Titulo.pdf")) == "autor-titulo"


def test_stem_sin_separador_devuelve_none():
    assert sugerir_id_desde_nombre(Path("informe-anual.pdf")) is None


def test_stem_que_normaliza_a_vacio_devuelve_none():
    assert sugerir_id_desde_nombre(Path("__.pdf")) is None


def test_no_toca_el_filesystem():
    ruta = Path("/no/existe/Autor__Titulo.pdf")

    assert sugerir_id_desde_nombre(ruta) == "autor-titulo"


def test_quita_tildes_y_colapsa_separadores():
    assert (
        sugerir_id_desde_nombre(Path("Julián__La Acción Humana.pdf"))
        == "julian-la-accion-humana"
    )
