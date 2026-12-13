"""Tests for core.ingestion.naming.sugerir_id_desde_nombre.

Spec: openspec/changes/2026-12-13-fix-ingest-batch-and-quarantine/specs/core-ingestion/spec.md
"""

from pathlib import Path

from core.ingestion.naming import sugerir_id_desde_nombre


def test_stem_con_separador_devuelve_id_normalizado():
    """Autor__Titulo.pdf → autor__titulo (preserva __ como separador)."""
    assert sugerir_id_desde_nombre(Path("Autor__Titulo.pdf")) == "autor__titulo"


def test_stem_sin_separador_devuelve_none():
    """informe-anual.pdf → None (no hay __)."""
    assert sugerir_id_desde_nombre(Path("informe-anual.pdf")) is None


def test_stem_que_normaliza_a_vacio_devuelve_none():
    """__.pdf → None (stem vacío tras normalizar)."""
    assert sugerir_id_desde_nombre(Path("__.pdf")) is None


def test_no_toca_el_filesystem():
    """Ruta inexistente no lanza excepción, solo normaliza el nombre."""
    ruta = Path("/no/existe/Autor__Titulo.pdf")
    assert sugerir_id_desde_nombre(ruta) == "autor__titulo"


def test_quita_tildes_y_colapsa_separadores():
    """Julián__La Acción Humana.pdf → julian__la-accion-humana."""
    assert (
        sugerir_id_desde_nombre(Path("Julián__La Acción Humana.pdf"))
        == "julian__la-accion-humana"
    )


def test_nombre_completo_con_autor_y_titulo():
    """Joseph_Alois_Schumpeter__Capitalismo, socialismo y democracia.pdf → 
    joseph-alois-schumpeter__capitalismo-socialismo-y-democracia"""
    assert (
        sugerir_id_desde_nombre(
            Path("Joseph_Alois_Schumpeter__Capitalismo, socialismo y democracia.pdf")
        )
        == "joseph-alois-schumpeter__capitalismo-socialismo-y-democracia"
    )


def test_multiples_guiones_bajos_en_cada_parte():
    """Joseph__Alois__Schumpeter__Titulo.pdf → joseph-alois-schumpeter__titulo
    (colapsa _ dentro de cada parte, pero preserva __ como separador principal)."""
    assert (
        sugerir_id_desde_nombre(Path("Joseph__Alois__Schumpeter__Titulo.pdf"))
        == "joseph-alois-schumpeter__titulo"
    )
