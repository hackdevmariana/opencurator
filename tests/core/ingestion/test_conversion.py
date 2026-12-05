"""Tests for convertir_pdf and convertir_url.

Spec: openspec/changes/add-ingestion-core/specs/core-ingestion/spec.md
"""

import os
from pathlib import Path

import pytest

from core.ingestion.converters import convertir_pdf, convertir_url

FIXTURE_PDF = Path(__file__).resolve().parents[2] / "fixtures" / "minimal.pdf"
HTML = (
    "<html><body><h1>La Escuela de Salamanca</h1>"
    "<p>Contenido de prueba sobre el derecho natural.</p></body></html>"
)


def _parchear_descarga(monkeypatch, html=HTML):
    monkeypatch.setattr(
        "core.ingestion.converters.trafilatura.fetch_url", lambda url: html
    )


# --- convertir_pdf ----------------------------------------------------------


def test_convertir_pdf_returns_non_empty_strings():
    cuerpo, crudo = convertir_pdf(str(FIXTURE_PDF))
    assert cuerpo.strip()
    assert crudo.strip()
    assert "Hello OpenCurator" in cuerpo


def test_convertir_pdf_missing_file_raises():
    with pytest.raises(FileNotFoundError):
        convertir_pdf("/no/existe/archivo.pdf")


def test_convertir_pdf_writes_no_files(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    antes = set(os.listdir("."))
    convertir_pdf(str(FIXTURE_PDF))
    assert set(os.listdir(".")) == antes


# --- convertir_url ----------------------------------------------------------


def test_convertir_url_returns_non_empty_strings(monkeypatch):
    _parchear_descarga(monkeypatch)
    cuerpo, crudo = convertir_url("https://example.com/articulo")
    assert cuerpo.strip()
    assert crudo.strip()


def test_convertir_url_extraction_failure_propagates(monkeypatch):
    _parchear_descarga(monkeypatch)

    def _boom(*args, **kwargs):
        raise RuntimeError("fallo del extractor")

    monkeypatch.setattr("core.ingestion.converters.trafilatura.extract", _boom)
    with pytest.raises(RuntimeError):
        convertir_url("https://example.com/articulo")


def test_convertir_url_empty_extraction_raises(monkeypatch):
    _parchear_descarga(monkeypatch)
    monkeypatch.setattr(
        "core.ingestion.converters.trafilatura.extract", lambda *a, **k: None
    )
    with pytest.raises(ValueError):
        convertir_url("https://example.com/articulo")


def test_convertir_url_download_failure_raises(monkeypatch):
    monkeypatch.setattr(
        "core.ingestion.converters.trafilatura.fetch_url", lambda url: None
    )
    with pytest.raises(ValueError):
        convertir_url("https://example.com/articulo")


def test_convertir_url_writes_no_files(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    _parchear_descarga(monkeypatch)
    antes = set(os.listdir("."))
    convertir_url("https://example.com/articulo")
    assert set(os.listdir(".")) == antes
