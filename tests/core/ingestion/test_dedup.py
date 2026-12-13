"""Tests for ``core.ingestion.dedup``.

Spec: openspec/changes/2026-12-13-add-dedup-command/specs/core-ingestion/spec.md
"""

from difflib import SequenceMatcher
from pathlib import Path

import pytest

from core.ingestion import dedup as modulo_dedup
from core.ingestion.dedup import detectar_duplicados, elegir_conservado

FIXTURE_PDF = Path(__file__).resolve().parents[2] / "fixtures" / "minimal.pdf"


def _crear(directorio: Path, nombre: str, contenido: bytes = b"x") -> Path:
    ruta = directorio / nombre
    ruta.write_bytes(contenido)
    return ruta


def _parchear_textos(monkeypatch, textos: dict[str, str]) -> None:
    """Replace ``convertir_pdf`` with a fake keyed by file name."""

    def _convertir(ruta):
        return textos[Path(ruta).name], textos[Path(ruta).name]

    monkeypatch.setattr(modulo_dedup, "convertir_pdf", _convertir)


def test_hash_identico_agrupa_al_100_sin_extraer(tmp_path, monkeypatch):
    primero = tmp_path / "primero.pdf"
    segundo = tmp_path / "segundo.pdf"
    primero.write_bytes(FIXTURE_PDF.read_bytes())
    segundo.write_bytes(FIXTURE_PDF.read_bytes())

    llamadas: list[Path] = []

    def _no_extraer(ruta):
        llamadas.append(ruta)
        raise AssertionError("no debe extraer texto de archivos idénticos")

    monkeypatch.setattr(modulo_dedup, "convertir_pdf", _no_extraer)

    grupos, omitidos = detectar_duplicados(tmp_path, 85)

    assert omitidos == []
    assert len(grupos) == 1
    assert grupos[0].rutas == (primero, segundo)
    assert [par.similitud for par in grupos[0].pares] == [100.0]
    assert llamadas == []


def test_similitud_92_con_umbral_85_agrupa(tmp_path, monkeypatch):
    primero = _crear(tmp_path, "primero.pdf", b"uno")
    segundo = _crear(tmp_path, "segundo.pdf", b"dos")
    texto_primero = "A" * 500
    texto_segundo = "A" * 460 + "B" * 40

    assert SequenceMatcher(
        None, texto_primero, texto_segundo, autojunk=False
    ).ratio() == pytest.approx(0.92)

    _parchear_textos(
        monkeypatch, {"primero.pdf": texto_primero, "segundo.pdf": texto_segundo}
    )

    grupos, omitidos = detectar_duplicados(tmp_path, 85)

    assert omitidos == []
    assert len(grupos) == 1
    assert grupos[0].rutas == (primero, segundo)
    assert grupos[0].pares[0].similitud == pytest.approx(92.0)


def test_similitud_70_con_umbral_85_no_agrupa(tmp_path, monkeypatch):
    primero = _crear(tmp_path, "primero.pdf", b"uno")
    _crear(tmp_path, "segundo.pdf", b"dos")
    texto_primero = "A" * 500
    texto_segundo = "A" * 350 + "B" * 150

    assert SequenceMatcher(
        None, texto_primero, texto_segundo, autojunk=False
    ).ratio() == pytest.approx(0.70)

    _parchear_textos(
        monkeypatch, {"primero.pdf": texto_primero, "segundo.pdf": texto_segundo}
    )

    grupos, omitidos = detectar_duplicados(tmp_path, 85)

    assert omitidos == []
    assert grupos == []
    assert primero.exists()


def test_tres_archivos_encadenados_forman_un_grupo(tmp_path, monkeypatch):
    _crear(tmp_path, "a.pdf", b"contenido-a")
    _crear(tmp_path, "b.pdf", b"contenido-b")
    _crear(tmp_path, "c.pdf", b"contenido-c")
    _parchear_textos(
        monkeypatch,
        {
            "a.pdf": "A" * 500,
            "b.pdf": "A" * 450 + "B" * 50,
            "c.pdf": "A" * 400 + "B" * 50 + "C" * 50,
        },
    )

    grupos, omitidos = detectar_duplicados(tmp_path, 85)

    assert omitidos == []
    assert len(grupos) == 1
    assert len(grupos[0].rutas) == 3
    assert [par.similitud for par in grupos[0].pares] == pytest.approx([90.0, 90.0])


def test_archivo_ilegible_se_omite_sin_abortar(tmp_path, monkeypatch):
    _crear(tmp_path, "a.pdf", b"contenido-a")
    _crear(tmp_path, "b.pdf", b"contenido-b")
    _crear(tmp_path, "malo.pdf", b"contenido-roto")

    def _convertir(ruta):
        if Path(ruta).name == "malo.pdf":
            raise ValueError("Error interno al convertir 'malo.pdf': PdfReadError")
        return "A" * 500, "A" * 500

    monkeypatch.setattr(modulo_dedup, "convertir_pdf", _convertir)

    grupos, omitidos = detectar_duplicados(tmp_path, 85)

    assert omitidos == ["malo.pdf"]
    assert len(grupos) == 1
    assert {ruta.name for ruta in grupos[0].rutas} == {"a.pdf", "b.pdf"}


def test_documentos_distintos_con_similitud_baja_no_se_agrupan(tmp_path, monkeypatch):
    """Regresión: dos PDFs distintos (caso PracticalAnarchy vs Anarquia) no se agrupan.

    El caso real reportó una similitud del 0.29%; aquí se fija el invariante con
    dos textos de contenido distinto cuya similitud es inferior al 5%.
    """
    _crear(tmp_path, "PracticalAnarchy.pdf", b"contenido-uno")
    _crear(tmp_path, "Anarquia_Cotidiana.pdf", b"contenido-dos")
    texto_uno = "abcde" * 200
    texto_dos = "fghij" * 200

    similitud = SequenceMatcher(None, texto_uno, texto_dos, autojunk=False).ratio()
    assert similitud < 0.05

    _parchear_textos(
        monkeypatch,
        {
            "PracticalAnarchy.pdf": texto_uno,
            "Anarquia_Cotidiana.pdf": texto_dos,
        },
    )

    grupos, omitidos = detectar_duplicados(tmp_path, 85)

    assert omitidos == []
    assert grupos == []


def test_elegir_conservado_prefiere_el_separador(tmp_path):
    limpio = tmp_path / "Autor__Titulo.pdf"
    otro = tmp_path / "copia.pdf"

    assert elegir_conservado([otro, limpio]) == limpio


def test_elegir_conservado_sin_separador_devuelve_el_alfabetico(tmp_path):
    primero = tmp_path / "Anarquia_Cotidiana.pdf"
    segundo = tmp_path / "PracticalAnarchy.pdf"

    assert elegir_conservado([segundo, primero]) == primero
