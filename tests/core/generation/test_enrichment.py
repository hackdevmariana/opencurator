"""Tests for profile reference enrichment (pure core logic).

Spec: openspec/changes/2026-12-14-add-enrich-profiles-command/specs/core-generation/spec.md
"""

from pathlib import Path

import pytest

from core.generation.enrichment import (
    ReferenciaContada,
    aplicar_referencias,
    aplicar_referencias_con_cambios,
    contar_referencias,
)
from core.ingestion.assembler import ensamblar_documento
from schemas.documento import DocumentoMetadata


def _doc(
    directorio: Path,
    nombre: str,
    titulo: str,
    cuerpo: str,
    autor: list[str] | None = None,
    resumen: str = "Resumen del documento.",
):
    metadatos: dict = {
        "titulo": titulo,
        "tags": [],
        "conceptos": [],
        "resumen": resumen,
    }
    if autor is not None:
        metadatos["autor"] = autor
    doc = ensamblar_documento(
        cuerpo,
        metadatos,
        {
            "id": DocumentoMetadata.generar_id(titulo),
            "tipo": "pdf",
            "archivo_original": "origen.pdf",
        },
    )
    directorio.mkdir(parents=True, exist_ok=True)
    ruta = directorio / nombre
    ruta.write_text(doc.to_markdown(cuerpo), encoding="utf-8")
    return doc, ruta


def _proyecto(tmp_path):
    perfiles = tmp_path / "_meta" / "perfiles"
    perfiles.mkdir(parents=True)
    return tmp_path, perfiles


def _perfil(
    entidad: str = "Ludwig von Mises",
    referencias: str = "",
    extra: str = "",
) -> str:
    return (
        "---\n"
        f"entidad: {entidad}\n"
        "generado: '2026-01-01T00:00:00+00:00'\n"
        "obras: []\n"
        "---\n"
        "\n"
        f"# Perfil: {entidad}\n"
        "\n"
        "## Resumen\n"
        "\n"
        "Textual.\n"
        "\n"
        "## Referencias\n"
        "\n"
        f"{referencias}"
        f"{extra}"
    )


# --- Conteo -----------------------------------------------------------------


def test_cuenta_menciones_en_cuerpo_a_traves_de_variantes(tmp_path):
    _, _ = _proyecto(tmp_path)
    doc, ruta = _doc(
        tmp_path / "10_docs",
        "a.md",
        "Documento A",
        "Mises escribió mucho.",
    )

    referencias = contar_referencias(
        "Ludwig von Mises", ["Mises"], [(doc, ruta)]
    )

    assert [(ref.conteo, ref.titulo) for ref in referencias] == [
        (1, "Documento A")
    ]
    assert referencias[0].ruta == ruta


def test_limites_de_palabra_evitan_coincidencias_parciales(tmp_path):
    _, _ = _proyecto(tmp_path)
    doc, ruta = _doc(
        tmp_path / "10_docs",
        "a.md",
        "Documento A",
        "The promises of politics are many.",
    )

    assert contar_referencias("Mises", [], [(doc, ruta)]) == []


def test_mencion_cubierta_por_dos_nombres_cuenta_una_vez(tmp_path):
    _, _ = _proyecto(tmp_path)
    doc, ruta = _doc(
        tmp_path / "10_docs",
        "a.md",
        "Documento A",
        "Ludwig von Mises escribió. Mises demostró.",
    )

    referencias = contar_referencias(
        "Ludwig von Mises", ["Mises"], [(doc, ruta)]
    )

    assert [ref.conteo for ref in referencias] == [2]


def test_ordena_por_conteo_descendente(tmp_path):
    _, _ = _proyecto(tmp_path)
    doc_a, ruta_a = _doc(
        tmp_path / "10_docs",
        "a.md",
        "Documento A",
        "Mises. Mises. Mises. Mises. Mises.",
    )
    doc_b, ruta_b = _doc(
        tmp_path / "10_docs",
        "b.md",
        "Documento B",
        "Mises. Mises.",
    )

    referencias = contar_referencias(
        "Ludwig von Mises", ["Mises"], [(doc_b, ruta_b), (doc_a, ruta_a)]
    )

    assert [ref.conteo for ref in referencias] == [5, 2]
    assert [ref.titulo for ref in referencias] == ["Documento A", "Documento B"]


# --- Aplicación de referencias ----------------------------------------------


def test_referencia_existente_se_refresca_sin_duplicar(tmp_path):
    proyecto, perfiles = _proyecto(tmp_path)
    doc = proyecto / "10_docs" / "a.md"
    texto = _perfil(
        referencias="- [Documento A](../../10_docs/a.md) · 9 menciones\n"
    )

    resultado = aplicar_referencias_con_cambios(
        texto, [ReferenciaContada(doc, "Documento A", 2)], perfiles
    )

    assert resultado.anadidas == 0
    assert resultado.actualizadas == 1
    assert resultado.texto.count("(../../10_docs/a.md)") == 1
    assert "· 2 menciones" in resultado.texto
    assert "9 menciones" not in resultado.texto


def test_referencia_sin_menciones_actuales_se_conserva(tmp_path):
    proyecto, perfiles = _proyecto(tmp_path)
    texto = _perfil(
        referencias="- [Documento A](../../10_docs/a.md) · 4 menciones\n"
    )

    resultado = aplicar_referencias_con_cambios(texto, [], perfiles)

    assert resultado.anadidas == 0
    assert resultado.actualizadas == 0
    assert "- [Documento A](../../10_docs/a.md) · 4 menciones" in resultado.texto


def test_lineas_no_parseables_se_preservan_al_final(tmp_path):
    proyecto, perfiles = _proyecto(tmp_path)
    doc_a = proyecto / "10_docs" / "a.md"
    doc_b = proyecto / "10_docs" / "b.md"
    texto = _perfil(
        referencias=(
            "- [Documento A](../../10_docs/a.md) · 2 menciones\n"
            "- nota manuscrita sin enlace\n"
        )
    )

    resultado = aplicar_referencias_con_cambios(
        texto,
        [
            ReferenciaContada(doc_a, "Documento A", 2),
            ReferenciaContada(doc_b, "Documento B", 5),
        ],
        perfiles,
    )

    assert resultado.anadidas == 1
    assert resultado.actualizadas == 1
    lineas = resultado.texto.split("## Referencias\n\n", 1)[1].splitlines()
    assert lineas[0] == "- [Documento B](../../10_docs/b.md) · 5 menciones"
    assert lineas[1] == "- [Documento A](../../10_docs/a.md) · 2 menciones"
    assert lineas[2] == "- nota manuscrita sin enlace"


def test_frontmatter_y_secciones_posteriores_byte_a_byte(tmp_path):
    proyecto, perfiles = _proyecto(tmp_path)
    doc = proyecto / "10_docs" / "a.md"
    texto = _perfil(extra="\n## Obras\n\n- La acción humana\n")

    resultado = aplicar_referencias_con_cambios(
        texto, [ReferenciaContada(doc, "Documento A", 3)], perfiles
    )

    assert (
        resultado.texto.split("## Referencias")[0]
        == texto.split("## Referencias")[0]
    )
    assert resultado.texto.endswith("## Obras\n\n- La acción humana\n")


def test_seccion_ausente_se_anade_al_final(tmp_path):
    proyecto, perfiles = _proyecto(tmp_path)
    doc = proyecto / "10_docs" / "a.md"
    texto = (
        "---\nentidad: Ludwig von Mises\n---\n\n"
        "# Perfil: Ludwig von Mises\n\n## Resumen\n\nTextual.\n"
    )

    resultado = aplicar_referencias_con_cambios(
        texto, [ReferenciaContada(doc, "Documento A", 1)], perfiles
    )

    assert "# Perfil: Ludwig von Mises" in resultado.texto
    assert resultado.texto.endswith(
        "## Referencias\n\n- [Documento A](../../10_docs/a.md) · 1 mención\n"
    )
    assert "## Resumen\n\nTextual.\n" in resultado.texto


def test_aplicar_dos_veces_es_idempotente(tmp_path):
    proyecto, perfiles = _proyecto(tmp_path)
    doc = proyecto / "10_docs" / "a.md"
    referencias = [ReferenciaContada(doc, "Documento A", 3)]

    primera = aplicar_referencias_con_cambios(
        _perfil(), referencias, perfiles
    )
    segunda = aplicar_referencias_con_cambios(
        primera.texto, referencias, perfiles
    )

    assert segunda.texto == primera.texto
    assert segunda.anadidas == 0
    assert segunda.actualizadas == 0
    assert aplicar_referencias(_perfil(), referencias, perfiles) == primera.texto


def test_perfil_sin_frontmatter_es_error():
    with pytest.raises(ValueError):
        aplicar_referencias("Texto sin frontmatter.", [], Path("/tmp"))


def test_funciones_puras_no_escriben_ficheros(tmp_path):
    proyecto, perfiles = _proyecto(tmp_path)
    doc, ruta = _doc(
        tmp_path / "10_docs", "a.md", "Documento A", "Mises escribió."
    )
    texto = _perfil()
    perfil_ruta = perfiles / "ludwig_von_mises.md"
    perfil_ruta.write_text(texto, encoding="utf-8")
    antes_doc = ruta.read_bytes()
    antes_perfil = perfil_ruta.read_bytes()

    referencias = contar_referencias(
        "Ludwig von Mises", [], [(doc, ruta)]
    )
    aplicar_referencias(texto, referencias, perfiles)

    assert ruta.read_bytes() == antes_doc
    assert perfil_ruta.read_bytes() == antes_perfil
