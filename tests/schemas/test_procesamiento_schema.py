"""Tests for the procesamiento-schema specification.

Spec: openspec/changes/add-metadata-schemas/specs/procesamiento-schema/spec.md
"""

from datetime import datetime, timezone

import pytest
from pydantic import ValidationError

from schemas.procesamiento import GeneracionMetadata, ProcesamientoMetadata

CONVERTED_AT = datetime(2026, 12, 5, 10, 0, tzinfo=timezone.utc)


def test_procesamiento_unknown_field_is_rejected():
    with pytest.raises(ValidationError) as exc:
        ProcesamientoMetadata(
            herramienta="marker", fecha_conversion=CONVERTED_AT, motor="otro"
        )
    assert "Extra inputs are not permitted" in str(exc.value)


def test_valid_tool_is_accepted():
    proc = ProcesamientoMetadata(herramienta="marker", fecha_conversion=CONVERTED_AT)
    assert proc.herramienta == "marker"


def test_missing_herramienta_is_rejected():
    with pytest.raises(ValidationError) as exc:
        ProcesamientoMetadata(fecha_conversion=CONVERTED_AT)
    assert "Field required" in str(exc.value)


def test_unknown_tool_is_rejected():
    with pytest.raises(ValidationError) as exc:
        ProcesamientoMetadata(herramienta="pdfium", fecha_conversion=CONVERTED_AT)
    message = str(exc.value)
    for allowed in ("markitdown", "marker", "trafilatura", "whisper", "manual"):
        assert allowed in message


def test_missing_fecha_conversion_is_rejected():
    with pytest.raises(ValidationError) as exc:
        ProcesamientoMetadata(herramienta="marker")
    assert "Field required" in str(exc.value)


def test_minimal_processing_record_is_valid():
    proc = ProcesamientoMetadata(herramienta="manual", fecha_conversion=CONVERTED_AT)
    assert proc.version_herramienta is None
    assert proc.palabras_estimadas is None


def test_generacion_unknown_field_is_rejected():
    with pytest.raises(ValidationError) as exc:
        GeneracionMetadata(clave_api="secret")
    assert "Extra inputs are not permitted" in str(exc.value)


def test_empty_generation_record_is_valid():
    gen = GeneracionMetadata()
    optional_fields = (
        "proveedor",
        "modelo",
        "fecha",
        "prompt_id",
        "prompt_version",
        "parametros",
        "tokens_entrada",
        "tokens_salida",
        "coste_estimado_eur",
    )
    for field in optional_fields:
        assert getattr(gen, field) is None


def test_full_generation_record_is_valid():
    gen = GeneracionMetadata(
        proveedor="ollama",
        modelo="qwen3",
        fecha=CONVERTED_AT,
        prompt_id="metadata-extractor",
        prompt_version="2.0",
        parametros={"temperature": 0.2},
        tokens_entrada=100,
        tokens_salida=20,
        coste_estimado_eur=0.0,
    )
    assert gen.proveedor == "ollama"
    assert gen.modelo == "qwen3"
    assert gen.fecha == CONVERTED_AT
    assert gen.prompt_id == "metadata-extractor"
    assert gen.prompt_version == "2.0"
    assert gen.parametros == {"temperature": 0.2}
    assert gen.tokens_entrada == 100
    assert gen.tokens_salida == 20
    assert gen.coste_estimado_eur == 0.0


def test_model_parameters_are_accepted():
    gen = GeneracionMetadata(parametros={"temperature": 0.2})
    assert gen.parametros == {"temperature": 0.2}
