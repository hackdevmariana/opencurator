"""Tests for ``core.export.obsidian``.

Spec: openspec/changes/2026-12-09-add-export-obsidian/specs/core-export/spec.md
"""

from pathlib import Path

import pytest
import yaml

from core.export.obsidian import (
    exportar_obsidian,
    renderizar_documento_obsidian,
)
from core.ingestion.assembler import ensamblar_documento
from core.query import leer_documento, rutas_documentos
from schemas.relacion import Relacion


@pytest.fixture
def proyecto(tmp_path: Path) -> Path:
    (tmp_path / "00_inbox").mkdir()
    (tmp_path / "10_docs").mkdir()
    return tmp_path


def _meta(titulo: str, doc_id: str, relaciones=(), tags=()):
    doc = ensamblar_documento(
        "Cuerpo del documento.",
        {"titulo": titulo, "tags": list(tags), "conceptos": [], "resumen": "Resumen."},
        {"id": "fuente-origen", "tipo": "pdf", "archivo_original": "origen.pdf"},
    )
    doc.id = doc_id
    doc.relaciones = list(relaciones)
    return doc


def _escribir(directorio: Path, meta) -> Path:
    directorio.mkdir(parents=True, exist_ok=True)
    destino = directorio / f"{meta.id}.md"
    destino.write_text(meta.to_markdown("Cuerpo del documento."), encoding="utf-8")
    return destino


def _separar_frontmatter(texto: str) -> dict:
    return yaml.safe_load(texto.split("---", 2)[1])


def test_frontmatter_gana_aliases_tras_titulo():
    meta = _meta("Documento de prueba", "doc-a", tags=["uno", "dos"])

    texto = renderizar_documento_obsidian(meta, "# Documento de prueba", {})
    datos = _separar_frontmatter(texto)

    claves = list(datos)
    assert claves.index("aliases") == claves.index("titulo") + 1
    assert datos["aliases"] == ["Documento de prueba"]
    assert datos["tags"] == ["uno", "dos"]


def test_relaciones_como_wiki_links_con_tipo_y_nota():
    meta = _meta(
        "Alfa", "alfa", [Relacion(destino="beta", tipo="apoya", nota="Misma tesis")]
    )

    texto = renderizar_documento_obsidian(meta, "# Alfa", {"beta": "Beta"})

    assert "## Relaciones" in texto
    assert "- [[beta|Beta]] — apoya — Misma tesis" in texto


def test_relacion_sin_nota_termina_en_el_tipo():
    meta = _meta("Alfa", "alfa", [Relacion(destino="beta", tipo="apoya")])

    texto = renderizar_documento_obsidian(meta, "# Alfa", {"beta": "Beta"})

    assert "- [[beta|Beta]] — apoya" in texto
    assert "— apoya —" not in texto


def test_relacion_rota_usa_el_id_sin_alias():
    meta = _meta("Alfa", "alfa", [Relacion(destino="gamma", tipo="cita")])

    texto = renderizar_documento_obsidian(meta, "# Alfa", {})

    assert "- [[gamma]] — cita" in texto
    assert "[[gamma|" not in texto


def test_sin_relaciones_no_anade_seccion_y_preserva_cuerpo():
    meta = _meta("Alfa", "alfa")
    cuerpo = "# Alfa\n\nCuerpo del documento."

    texto = renderizar_documento_obsidian(meta, cuerpo, {})

    assert "## Relaciones" not in texto
    assert texto.endswith("---\n\n\n" + cuerpo)


def test_render_reproduce_el_layout_original(proyecto: Path):
    original = _escribir(proyecto / "00_inbox", _meta("Alfa", "alfa"))
    texto_original = original.read_text(encoding="utf-8")
    meta, cuerpo = leer_documento(proyecto, "alfa")

    texto = renderizar_documento_obsidian(meta, cuerpo, {})

    assert texto.split("---", 2)[2] == texto_original.split("---", 2)[2]


def test_render_es_puro(monkeypatch):
    def _no_io(*args, **kwargs):
        raise AssertionError("renderizar no debe hacer I/O")

    monkeypatch.setattr(Path, "read_text", _no_io)
    monkeypatch.setattr(Path, "write_text", _no_io)

    texto = renderizar_documento_obsidian(_meta("Alfa", "alfa"), "# Alfa", {})

    assert texto.startswith("---\n")


def test_exportar_escribe_un_archivo_por_documento_y_cuenta(proyecto: Path):
    _escribir(proyecto / "00_inbox", _meta("Alfa", "alfa"))
    _escribir(proyecto / "10_docs", _meta("Beta", "beta"))
    (proyecto / "00_inbox" / "roto.md").write_text(
        "sin frontmatter\n", encoding="utf-8"
    )
    originales = {ruta: ruta.read_bytes() for ruta in rutas_documentos(proyecto)}
    salida = proyecto / "_export" / "obsidian"

    exportados, omitidos = exportar_obsidian(proyecto, salida)

    assert (exportados, omitidos) == (2, 1)
    assert (salida / "alfa.md").is_file()
    assert (salida / "beta.md").is_file()
    assert all(ruta.read_bytes() == datos for ruta, datos in originales.items())


def test_exportar_incluye_titulos_de_destino(proyecto: Path):
    _escribir(proyecto / "00_inbox", _meta("Alfa", "alfa"))
    _escribir(
        proyecto / "10_docs",
        _meta("Beta", "beta", [Relacion(destino="alfa", tipo="apoya")]),
    )

    exportar_obsidian(proyecto, proyecto / "_export" / "obsidian")

    beta = (proyecto / "_export" / "obsidian" / "beta.md").read_text(encoding="utf-8")
    assert "- [[alfa|Alfa]] — apoya" in beta


def test_clean_borra_huerfanos_antes_de_escribir(proyecto: Path):
    _escribir(proyecto / "00_inbox", _meta("Alfa", "alfa"))
    salida = proyecto / "_export" / "obsidian"
    salida.mkdir(parents=True)
    huerfano = salida / "borrado.md"
    huerfano.write_text("viejo", encoding="utf-8")

    exportar_obsidian(proyecto, salida, clean=True)

    assert not huerfano.exists()
    assert (salida / "alfa.md").is_file()


def test_sin_clean_conserva_archivos_ajenos(proyecto: Path):
    _escribir(proyecto / "00_inbox", _meta("Alfa", "alfa"))
    salida = proyecto / "_export" / "obsidian"
    salida.mkdir(parents=True)
    ajeno = salida / "nota.txt"
    ajeno.write_text("no se toca", encoding="utf-8")

    exportar_obsidian(proyecto, salida)

    assert ajeno.read_text(encoding="utf-8") == "no se toca"


def test_sin_validos_no_crea_carpeta(proyecto: Path):
    (proyecto / "00_inbox" / "roto.md").write_text(
        "sin frontmatter\n", encoding="utf-8"
    )
    salida = proyecto / "_export" / "obsidian"

    assert exportar_obsidian(proyecto, salida) == (0, 1)
    assert not salida.exists()


def test_sin_proyecto_falla_con_oc_init(tmp_path: Path):
    with pytest.raises(FileNotFoundError, match="oc init"):
        exportar_obsidian(tmp_path, tmp_path / "_export" / "obsidian")
