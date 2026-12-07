"""Tests for ``core.cleaning``.

Spec: openspec/changes/add-normalize/specs/cli-layer/spec.md
"""

from pathlib import Path

from core.cleaning import actualizar_hash_cuerpo, limpiar_contenido
from core.ingestion.assembler import ensamblar_documento
from schemas.documento import DocumentoMetadata


def _documento(cuerpo: str):
    return ensamblar_documento(
        cuerpo,
        {
            "titulo": "Documento de prueba",
            "tags": [],
            "conceptos": [],
            "resumen": "Resumen del documento.",
        },
        {
            "id": "fuente-origen",
            "tipo": "pdf",
            "archivo_original": "origen.pdf",
        },
    )


def test_une_corte_silabico():
    assert limpiar_contenido("el ga-\nto") == "el gato"


def test_conserva_guion_de_apellido_compuesto():
    assert limpiar_contenido("Pérez-\nReverte") == "Pérez-Reverte"


def test_elimina_linea_de_paginacion():
    assert limpiar_contenido("Hola\n42\nMundo") == "Hola\nMundo"


def test_une_lineas_normales():
    assert limpiar_contenido("esto es\nuna prueba") == "esto es una prueba"


def test_no_une_tras_puntuacion_ni_antes_de_bloques():
    assert (
        limpiar_contenido("Termina la frase.\n# Siguiente título")
        == "Termina la frase.\n# Siguiente título"
    )
    assert (
        limpiar_contenido("Parrafo sin punto\n- item\n- otro")
        == "Parrafo sin punto\n- item\n- otro"
    )


def test_no_toca_bloques_de_codigo():
    texto = "Antes\n```\ncodigo  doble\n-\nto\n```\nDespues"

    assert limpiar_contenido(texto) == texto


def test_idempotente():
    texto = "el ga-\nto\n42\nesto es\nuna prueba"
    limpio = limpiar_contenido(texto)

    assert limpiar_contenido(limpio) == limpio


def test_actualizar_hash_cuerpo_cambia_el_hash(tmp_path: Path):
    original = _documento("Cuerpo original.")
    ruta = tmp_path / "doc.md"
    ruta.write_text(original.to_markdown("Cuerpo original."), encoding="utf-8")

    hash_original = DocumentoMetadata.desde_markdown(
        ruta.read_text(encoding="utf-8")
    ).hash_cuerpo

    ruta.write_text(
        original.to_markdown("Cuerpo  modificado."), encoding="utf-8"
    )
    assert actualizar_hash_cuerpo(ruta) is True

    texto = ruta.read_text(encoding="utf-8")
    hash_nuevo = DocumentoMetadata.desde_markdown(texto).hash_cuerpo
    cuerpo = texto.split("---", 2)[2]

    assert hash_nuevo != hash_original
    assert hash_nuevo == DocumentoMetadata.calcular_hash(cuerpo)
    assert DocumentoMetadata.desde_markdown(texto).titulo == "Documento de prueba"


def test_actualizar_hash_sin_frontmatter(tmp_path: Path):
    ruta = tmp_path / "suelto.md"
    ruta.write_text("Sin frontmatter.\n", encoding="utf-8")

    assert actualizar_hash_cuerpo(ruta) is False
    assert ruta.read_text(encoding="utf-8") == "Sin frontmatter.\n"


def test_pagina_con_varios_numeros_y_tabuladores():
    from core.cleaning import _eliminar_paginacion

    texto = "texto\n93\t272\t04\t47\nsiguiente"

    assert _eliminar_paginacion(texto) == "texto\nsiguiente"
    assert limpiar_contenido(texto) == "texto siguiente"


def test_no_une_tras_punto_con_tabulador_final():
    texto = "Termina la frase.\t\n     Ciertamente sigue."
    limpio = limpiar_contenido(texto)

    assert "frase." in limpio
    assert "frase. Ciertamente" not in limpio
    assert limpiar_contenido(limpio) == limpio


def test_pagina_con_espacio_no_rompible():
    from core.cleaning import _eliminar_paginacion

    texto = "texto\n \xa010\t\nsiguiente"

    assert _eliminar_paginacion(texto) == "texto\nsiguiente"


def test_idempotente_con_nbsp_y_tabuladores():
    texto = (
        "el ga-\nto\n \xa010\t\n"
        " \xa0de Noviembre\t\n \xa0continua aqui"
    )
    limpio = limpiar_contenido(texto)

    assert "el gato" in limpio
    assert "10" not in limpio
    assert limpiar_contenido(limpio) == limpio
