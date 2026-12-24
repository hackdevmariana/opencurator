"""Tests for core.page_filter.

Spec: openspec/changes/2026-12-22-add-triage-page-filter/specs/core-page-filter/spec.md
"""

from pathlib import Path

import pytest

from core.page_filter import (
    DECISION_ACEPTADO,
    DECISION_DEMASIADO_CORTO,
    DECISION_DEMASIADO_LARGO,
    DECISION_DESCONOCIDO,
    MOTIVO_DEMASIADO_CORTO,
    MOTIVO_DEMASIADO_LARGO,
    contar_paginas,
    evaluar_filtro_paginas,
    validar_limites_paginas,
)


def test_sin_limites_no_inspecciona_archivo(tmp_path: Path, monkeypatch) -> None:
    ruta = tmp_path / "no_existe.pdf"

    def boom(*args, **kwargs):
        raise AssertionError("no debe leerse el archivo")

    monkeypatch.setattr("core.page_filter.PdfReader", boom)
    resultado = evaluar_filtro_paginas(ruta, min_pages=None, max_pages=None)

    assert resultado.decision == DECISION_ACEPTADO
    assert resultado.paginas is None
    assert resultado.filtro_activo is False
    assert resultado.motivo is None


def test_pdf_dentro_de_rango_inclusivo() -> None:
    ruta = Path("tests/fixtures/minimal.pdf")
    # minimal.pdf tiene 1 página
    resultado = evaluar_filtro_paginas(ruta, min_pages=1, max_pages=1)
    assert resultado.decision == DECISION_ACEPTADO
    assert resultado.paginas == 1


def test_pdf_demasiado_corto() -> None:
    ruta = Path("tests/fixtures/minimal.pdf")
    resultado = evaluar_filtro_paginas(ruta, min_pages=10)
    assert resultado.decision == DECISION_DEMASIADO_CORTO
    assert resultado.motivo == MOTIVO_DEMASIADO_CORTO
    assert resultado.paginas == 1


def test_pdf_demasiado_largo(tmp_path: Path, monkeypatch) -> None:
    ruta = tmp_path / "largo.pdf"
    ruta.write_bytes(b"%PDF-fake")

    class FakeReader:
        def __init__(self, _archivo):
            self.pages = [object()] * 250

    monkeypatch.setattr("core.page_filter.PdfReader", FakeReader)
    resultado = evaluar_filtro_paginas(ruta, max_pages=200)
    assert resultado.decision == DECISION_DEMASIADO_LARGO
    assert resultado.motivo == MOTIVO_DEMASIADO_LARGO
    assert resultado.paginas == 250


def test_pdf_cero_paginas_es_conocido(tmp_path: Path, monkeypatch) -> None:
    ruta = tmp_path / "vacio.pdf"
    ruta.write_bytes(b"%PDF-fake")

    class FakeReader:
        def __init__(self, _archivo):
            self.pages = []

    monkeypatch.setattr("core.page_filter.PdfReader", FakeReader)
    resultado = evaluar_filtro_paginas(ruta, min_pages=1)
    assert resultado.decision == DECISION_DEMASIADO_CORTO
    assert resultado.paginas == 0


def test_pdf_cifrado_o_corrupto_es_desconocido(tmp_path: Path, monkeypatch) -> None:
    ruta = tmp_path / "roto.pdf"
    ruta.write_bytes(b"no soy pdf")

    class FakeReader:
        def __init__(self, _archivo):
            raise RuntimeError("encrypted/corrupt")

    monkeypatch.setattr("core.page_filter.PdfReader", FakeReader)
    resultado = evaluar_filtro_paginas(ruta, min_pages=1)
    assert resultado.decision == DECISION_DESCONOCIDO
    assert resultado.paginas is None
    assert resultado.motivo is None


def test_no_pdf_es_desconocido(tmp_path: Path) -> None:
    md = tmp_path / "nota.md"
    md.write_text("hola", encoding="utf-8")
    txt = tmp_path / "nota.txt"
    txt.write_text("hola", encoding="utf-8")

    assert contar_paginas(md) is None
    assert evaluar_filtro_paginas(md, min_pages=1).decision == DECISION_DESCONOCIDO
    assert evaluar_filtro_paginas(txt, max_pages=1).decision == DECISION_DESCONOCIDO


def test_limites_invalidos_lanzan() -> None:
    with pytest.raises(ValueError):
        validar_limites_paginas(20, 10)
    with pytest.raises(ValueError):
        validar_limites_paginas(-1, None)
    with pytest.raises(ValueError):
        validar_limites_paginas(None, -5)
    with pytest.raises(ValueError):
        evaluar_filtro_paginas(Path("x.pdf"), min_pages=2, max_pages=1)


def test_contar_paginas_pdf_real() -> None:
    assert contar_paginas(Path("tests/fixtures/minimal.pdf")) == 1
