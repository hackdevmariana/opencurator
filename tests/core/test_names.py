"""Tests for ``core.names`` (normalización de nombres de autor)."""

from core.names import normalizar_autor


def test_normalizar_autor_iguala_iniciales_y_particulas():
    assert normalizar_autor("Murray N. Rothbard") == "murray rothbard"
    assert normalizar_autor("Murray Rothbard") == "murray rothbard"
    assert normalizar_autor("Ludwig von Mises") == "ludwig mises"
    assert normalizar_autor("Ludwig Mises") == "ludwig mises"
    assert normalizar_autor("Friedrich A. Hayek") == "friedrich hayek"
    assert normalizar_autor("Jesús Huerta de Soto") == "jesus huerta soto"
    assert normalizar_autor("Jesus Huerta Soto") == "jesus huerta soto"


def test_normalizar_autor_no_altera_el_nombre_mostrado():
    nombre = "Murray N. Rothbard"
    normalizar_autor(nombre)
    assert nombre == "Murray N. Rothbard"
