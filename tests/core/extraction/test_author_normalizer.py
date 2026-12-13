"""Tests for ``core.extraction.author_normalizer``.

Spec: openspec/changes/2026-12-12-add-author-normalization-rename-pdfs/specs/core-extraction/spec.md
"""

from pathlib import Path

import yaml

from core.extraction.author_normalizer import normalizar_autor_desde_perfiles


def _escribir(carpeta: Path, nombre: str, datos: dict) -> Path:
    carpeta.mkdir(parents=True, exist_ok=True)
    ruta = carpeta / f"{nombre}.md"
    ruta.write_text(
        "---\n"
        + yaml.safe_dump(datos, sort_keys=False, allow_unicode=True)
        + "---\n",
        encoding="utf-8",
    )
    return ruta


def test_coincidencia_por_entidad_ignora_mayusculas(tmp_path):
    perfiles = tmp_path / "perfiles"
    _escribir(
        perfiles, "joseph-a-schumpeter", {"entidad": "Joseph Alois Schumpeter"}
    )

    assert (
        normalizar_autor_desde_perfiles("joseph alois schumpeter", perfiles)
        == "Joseph Alois Schumpeter"
    )


def test_coincidencia_por_variante(tmp_path):
    perfiles = tmp_path / "perfiles"
    _escribir(
        perfiles,
        "joseph-a-schumpeter",
        {
            "entidad": "Joseph Alois Schumpeter",
            "variantes": ["Joseph A. Schumpeter", "Schumpeter"],
        },
    )

    assert (
        normalizar_autor_desde_perfiles("Joseph A. Schumpeter", perfiles)
        == "Joseph Alois Schumpeter"
    )


def test_acentos_y_mayusculas_no_impiden_la_coincidencia(tmp_path):
    perfiles = tmp_path / "perfiles"
    _escribir(perfiles, "garcia-marquez", {"entidad": "Gabriel García Márquez"})

    assert (
        normalizar_autor_desde_perfiles("GABRIEL GARCIA MARQUEZ", perfiles)
        == "Gabriel García Márquez"
    )


def test_sin_coincidencia_devuelve_none(tmp_path):
    perfiles = tmp_path / "perfiles"
    _escribir(perfiles, "mises", {"entidad": "Ludwig von Mises"})

    assert normalizar_autor_desde_perfiles("Friedrich Hayek", perfiles) is None


def test_perfil_sin_variantes_es_valido(tmp_path):
    perfiles = tmp_path / "perfiles"
    _escribir(perfiles, "mises", {"entidad": "Ludwig von Mises"})

    assert (
        normalizar_autor_desde_perfiles("Ludwig von Mises", perfiles)
        == "Ludwig von Mises"
    )


def test_directorio_inexistente_devuelve_none(tmp_path):
    assert (
        normalizar_autor_desde_perfiles("Autor", tmp_path / "no-existe") is None
    )


def test_primera_coincidencia_en_orden_alfabetico(tmp_path):
    perfiles = tmp_path / "perfiles"
    _escribir(
        perfiles, "b", {"entidad": "Segunda", "variantes": ["Schumpeter"]}
    )
    _escribir(perfiles, "a", {"entidad": "Primera", "variantes": ["Schumpeter"]})

    assert normalizar_autor_desde_perfiles("Schumpeter", perfiles) == "Primera"


def test_frontmatter_ilegible_se_salta(tmp_path):
    perfiles = tmp_path / "perfiles"
    perfiles.mkdir()
    (perfiles / "roto.md").write_text("---\nentidad: [\n---\n", encoding="utf-8")
    _escribir(perfiles, "bueno", {"entidad": "Autor Bueno"})

    assert normalizar_autor_desde_perfiles("Autor Bueno", perfiles) == "Autor Bueno"


def test_perfil_sin_entidad_se_salta(tmp_path):
    perfiles = tmp_path / "perfiles"
    _escribir(perfiles, "sin-entidad", {"generado": "2026-01-01T00:00:00Z"})
    _escribir(perfiles, "bueno", {"entidad": "Autor Bueno"})

    assert normalizar_autor_desde_perfiles("Autor Bueno", perfiles) == "Autor Bueno"


def test_variantes_no_string_se_ignoran(tmp_path):
    perfiles = tmp_path / "perfiles"
    _escribir(
        perfiles,
        "mises",
        {"entidad": "Ludwig von Mises", "variantes": [123, "", "Mises"]},
    )

    assert "Ludwig von Mises" == normalizar_autor_desde_perfiles("Mises", perfiles)


def test_no_escribe_nada(tmp_path):
    perfiles = tmp_path / "perfiles"
    ruta = _escribir(
        perfiles,
        "mises",
        {"entidad": "Ludwig von Mises", "variantes": ["Mises"]},
    )
    antes = (ruta.read_bytes(), ruta.stat().st_mtime_ns)

    normalizar_autor_desde_perfiles("Mises", perfiles)

    assert (ruta.read_bytes(), ruta.stat().st_mtime_ns) == antes


def test_fallback_casa_entidad_mas_larga(tmp_path):
    perfiles = tmp_path / "perfiles"
    _escribir(perfiles, "anaxagoras", {"entidad": "Anaxágoras de Clazomene"})

    assert (
        normalizar_autor_desde_perfiles("Anaxágoras", perfiles)
        == "Anaxágoras de Clazomene"
    )


def test_fallback_casa_entidad_contenida_en_el_autor(tmp_path):
    perfiles = tmp_path / "perfiles"
    _escribir(perfiles, "anaxagoras", {"entidad": "Anaxágoras"})

    assert (
        normalizar_autor_desde_perfiles("Anaxágoras de Clazomene", perfiles)
        == "Anaxágoras"
    )


def test_fallback_no_casa_claves_de_menos_de_cinco_caracteres(tmp_path):
    perfiles = tmp_path / "perfiles"
    _escribir(perfiles, "aristoteles", {"entidad": "Aristóteles"})

    assert normalizar_autor_desde_perfiles("A", perfiles) is None


def test_fallback_casa_apellido_dentro_de_la_entidad(tmp_path):
    perfiles = tmp_path / "perfiles"
    _escribir(perfiles, "terry-anderson", {"entidad": "Terry L. Anderson"})

    assert normalizar_autor_desde_perfiles("Anderson", perfiles) == "Terry L. Anderson"


def test_fallback_ambiguo_devuelve_none(tmp_path):
    perfiles = tmp_path / "perfiles"
    _escribir(perfiles, "james-anderson", {"entidad": "James Anderson"})
    _escribir(perfiles, "terry-anderson", {"entidad": "Terry L. Anderson"})

    assert normalizar_autor_desde_perfiles("Anderson", perfiles) is None


def test_match_exacto_prevalece_sobre_el_fallback(tmp_path):
    perfiles = tmp_path / "perfiles"
    _escribir(perfiles, "a-largo", {"entidad": "Anaxágoras de Clazomene"})
    _escribir(perfiles, "b-corto", {"entidad": "Anaxágoras"})

    assert normalizar_autor_desde_perfiles("Anaxágoras", perfiles) == "Anaxágoras"
