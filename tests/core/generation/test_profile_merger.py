"""Tests for ``core.generation.profile_merger``.

Spec: openspec/changes/2026-12-13-add-merge-profiles-command/specs/core-generation/spec.md
"""

from pathlib import Path

import yaml

from core.generation.profile_merger import (
    GrupoFusion,
    detectar_duplicados,
    fusionar_perfiles,
)


def _escribir_perfil(
    directorio: Path,
    slug: str,
    entidad: str,
    variantes: list[str] | None = None,
    obras: list[dict] | None = None,
    resumen: str = "Resumen compartido.",
    referencias: list[str] | None = None,
    generado: str = "2026-01-01T00:00:00Z",
) -> Path:
    datos: dict = {
        "entidad": entidad,
        "generado": generado,
        "obras": obras or [],
    }
    if variantes:
        datos["variantes"] = variantes
    frontmatter = yaml.safe_dump(datos, sort_keys=False, allow_unicode=True)
    refs = "\n".join(referencias or [])
    cuerpo = (
        f"# Perfil: {entidad}\n\n"
        f"Generado automáticamente el {generado}\n\n"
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


def _frontmatter_de(contenido: str) -> dict:
    partes = contenido.split("---", 2)
    return yaml.safe_load(partes[1])


def _seccion(contenido: str, titulo: str, siguiente: str) -> str:
    inicio = contenido.index(titulo)
    fin = contenido.index(siguiente, inicio)
    return contenido[inicio:fin]


def test_detecta_duplicados_por_variantes(tmp_path):
    mises = _escribir_perfil(
        tmp_path,
        "mises",
        "Mises",
        variantes=["Mises"],
    )
    ludwig = _escribir_perfil(
        tmp_path,
        "ludwig-von-mises",
        "Ludwig von Mises",
        variantes=["Ludwig von Mises", "Ludwig Mises", "Mises"],
    )

    grupos, omitidos = detectar_duplicados(tmp_path)

    assert omitidos == []
    assert len(grupos) == 1
    assert grupos[0].primaria == ludwig
    assert grupos[0].secundarias == (mises,)


def test_normalizacion_ignora_tildes_mayusculas_y_particulas(tmp_path):
    _escribir_perfil(tmp_path, "julian-mises", "Julián Mises")
    _escribir_perfil(
        tmp_path,
        "ludwig-mises",
        "Ludwig von Mises",
        variantes=["julian mises"],
    )

    grupos, omitidos = detectar_duplicados(tmp_path)

    assert omitidos == []
    assert len(grupos) == 1
    assert len(grupos[0].secundarias) == 1


def test_grupo_encadenado_forma_un_solo_grupo(tmp_path):
    _escribir_perfil(tmp_path, "mises", "Mises", variantes=["Mises"])
    _escribir_perfil(
        tmp_path, "ludwig-mises", "Ludwig Mises", variantes=["Mises"]
    )
    ludwig_von = _escribir_perfil(
        tmp_path, "ludwig-von-mises", "Ludwig von Mises", variantes=["Ludwig Mises"]
    )

    grupos, omitidos = detectar_duplicados(tmp_path)

    assert omitidos == []
    assert len(grupos) == 1
    assert grupos[0].primaria == ludwig_von
    assert [ruta.name for ruta in grupos[0].secundarias] == [
        "ludwig-mises.md",
        "mises.md",
    ]


def test_primario_empata_por_contenido_del_cuerpo(tmp_path):
    corto = _escribir_perfil(tmp_path, "perfil-a", "Entidad", resumen="Corto.")
    largo = _escribir_perfil(
        tmp_path,
        "perfil-b",
        "Entidad",
        resumen="Un resumen mucho más largo que el otro perfil.",
    )

    grupos, omitidos = detectar_duplicados(tmp_path)

    assert omitidos == []
    assert len(grupos) == 1
    assert grupos[0].primaria == largo
    assert grupos[0].secundarias == (corto,)


def test_sin_duplicados_devuelve_vacio(tmp_path):
    _escribir_perfil(tmp_path, "mises", "Mises")
    _escribir_perfil(tmp_path, "rothbard", "Murray Rothbard")

    grupos, omitidos = detectar_duplicados(tmp_path)

    assert grupos == []
    assert omitidos == []


def test_perfil_ilegible_se_omite_sin_abortar(tmp_path):
    (tmp_path / "roto.md").write_text("sin frontmatter\n", encoding="utf-8")
    _escribir_perfil(tmp_path, "mises", "Mises", variantes=["Mises"])
    _escribir_perfil(
        tmp_path, "ludwig-von-mises", "Ludwig von Mises", variantes=["Mises"]
    )

    grupos, omitidos = detectar_duplicados(tmp_path)

    assert omitidos == ["roto.md"]
    assert len(grupos) == 1


def test_fusion_une_variantes_sin_duplicados(tmp_path):
    primaria = _escribir_perfil(
        tmp_path, "ludwig-von-mises", "Ludwig von Mises", variantes=["Ludwig Mises"]
    )
    secundaria = _escribir_perfil(
        tmp_path,
        "mises",
        "Mises",
        variantes=["Mises", "ludwig mises"],
    )
    grupo = GrupoFusion(primaria=primaria, secundarias=(secundaria,))

    fusionado = fusionar_perfiles(grupo)

    datos = _frontmatter_de(fusionado.contenido)
    assert datos["variantes"] == ["Ludwig Mises", "Mises"]
    assert datos["entidad"] == "Ludwig von Mises"


def test_fusion_une_obras_por_titulo(tmp_path):
    primaria = _escribir_perfil(
        tmp_path,
        "ludwig-von-mises",
        "Ludwig von Mises",
        obras=[{"titulo": "La Acción Humana", "origen": "metadatos"}],
    )
    secundaria = _escribir_perfil(
        tmp_path,
        "mises",
        "Mises",
        obras=[
            {"titulo": "la accion humana", "origen": "ia"},
            {"titulo": "Burocracia", "origen": "ia"},
        ],
    )
    grupo = GrupoFusion(primaria=primaria, secundarias=(secundaria,))

    fusionado = fusionar_perfiles(grupo)

    obras = _frontmatter_de(fusionado.contenido)["obras"]
    assert obras == [
        {"titulo": "La Acción Humana", "origen": "metadatos"},
        {"titulo": "Burocracia", "origen": "ia"},
    ]


def test_fusion_conserva_el_cuerpo_y_combina_referencias(tmp_path):
    referencia_a = "- [Doc A](../../00_inbox/a.md) (2 menciones)"
    referencia_b = "- [Doc B](../../10_docs/b.md) (1 mención)"
    primaria = _escribir_perfil(
        tmp_path,
        "ludwig-von-mises",
        "Ludwig von Mises",
        resumen="Resumen del primario.",
        referencias=[referencia_a],
    )
    secundaria = _escribir_perfil(
        tmp_path,
        "mises",
        "Mises",
        resumen="Resumen del secundario.",
        referencias=[referencia_a, referencia_b],
    )
    original = primaria.read_text(encoding="utf-8")
    grupo = GrupoFusion(primaria=primaria, secundarias=(secundaria,))

    fusionado = fusionar_perfiles(grupo)

    seccion_original = _seccion(
        original, "## Resumen", "## Obras mencionadas"
    )
    seccion_fusionada = _seccion(
        fusionado.contenido, "## Resumen", "## Obras mencionadas"
    )
    assert seccion_fusionada == seccion_original
    assert "Resumen del secundario." not in fusionado.contenido
    assert fusionado.contenido.count("00_inbox/a.md") == 1
    assert referencia_b in fusionado.contenido


def test_fusion_no_escribe_en_disco(tmp_path):
    _escribir_perfil(tmp_path, "mises", "Mises", variantes=["Mises"])
    _escribir_perfil(
        tmp_path, "ludwig-von-mises", "Ludwig von Mises", variantes=["Mises"]
    )
    antes = {
        ruta.name: ruta.read_text(encoding="utf-8")
        for ruta in sorted(tmp_path.glob("*.md"))
    }

    grupos, _ = detectar_duplicados(tmp_path)
    fusionar_perfiles(grupos[0])

    despues = {
        ruta.name: ruta.read_text(encoding="utf-8")
        for ruta in sorted(tmp_path.glob("*.md"))
    }
    assert despues == antes


def test_fusion_conserva_el_generado_del_primario(tmp_path):
    primaria = _escribir_perfil(
        tmp_path,
        "ludwig-von-mises",
        "Ludwig von Mises",
        variantes=["Mises"],
        generado="2026-02-01T00:00:00Z",
    )
    secundaria = _escribir_perfil(
        tmp_path,
        "mises",
        "Mises",
        variantes=["Mises"],
        generado="2026-01-01T00:00:00Z",
    )
    grupo = GrupoFusion(primaria=primaria, secundarias=(secundaria,))

    fusionado = fusionar_perfiles(grupo)

    assert _frontmatter_de(fusionado.contenido)["generado"] == "2026-02-01T00:00:00Z"
