"""Tests for ensamblar_documento.

Spec: openspec/changes/add-ingestion-core/specs/core-ingestion/spec.md
"""

import hashlib
from datetime import datetime, timedelta, timezone

import pytest
from pydantic import ValidationError

from core.ingestion.assembler import ensamblar_documento
from schemas.documento import DocumentoMetadata
from schemas.fuente import FuenteItem

CUERPO = "# La Escuela de Salamanca\n\nContenido del documento."
FUENTE_PDF = {
    "id": "fuente-pdf-001",
    "tipo": "pdf",
    "archivo_original": "raw/escuela-salamanca.pdf",
}
METADATOS = {
    "titulo": "La Escuela de Salamanca",
    "tags": ["historia"],
    "resumen": "Un resumen propuesto por el LLM.",
    "conceptos": ["derecho-natural"],
}


def _ensamblar(**overrides):
    args = {
        "cuerpo": CUERPO,
        "metadatos_propuestos": dict(METADATOS),
        "fuente_original": dict(FUENTE_PDF),
    }
    args.update(overrides)
    return ensamblar_documento(**args)


def test_id_is_derived_from_titulo():
    doc = _ensamblar()
    assert doc.id == DocumentoMetadata.generar_id(METADATOS["titulo"])


def test_hash_cuerpo_equals_calcular_hash_of_body():
    assert _ensamblar().hash_cuerpo == DocumentoMetadata.calcular_hash(CUERPO)


def test_governance_defaults_are_applied():
    doc = _ensamblar()
    assert doc.revision.estado == "borrador"
    assert doc.vigencia.estado == "vigente"


def test_dates_are_aware_utc_datetimes():
    doc = _ensamblar()
    assert doc.fecha_creacion.tzinfo is not None
    assert doc.fecha_creacion.utcoffset() == timedelta(0)
    assert doc.fecha_modificacion == doc.fecha_creacion
    assert abs(datetime.now(timezone.utc) - doc.fecha_creacion) < timedelta(minutes=5)


def test_llm_proposed_computed_fields_are_ignored():
    metadatos = {
        **METADATOS,
        "id": "id-inyectado",
        "hash_cuerpo": "sha256:" + "f" * 64,
        "fecha_creacion": "1999-01-01T00:00:00Z",
    }
    doc = _ensamblar(metadatos_propuestos=metadatos)
    assert doc.id == DocumentoMetadata.generar_id(METADATOS["titulo"])
    assert doc.hash_cuerpo == DocumentoMetadata.calcular_hash(CUERPO)


def test_missing_titulo_raises_field_required():
    metadatos = {"tags": [], "resumen": "r", "conceptos": []}
    with pytest.raises(ValidationError) as exc:
        _ensamblar(metadatos_propuestos=metadatos)
    assert "Field required" in str(exc.value)


def test_valid_source_dict_becomes_fuente_item():
    doc = _ensamblar()
    assert len(doc.fuentes) == 1
    assert isinstance(doc.fuentes[0], FuenteItem)
    assert doc.fuentes[0].id == "fuente-pdf-001"


def test_invalid_source_dict_is_rejected():
    with pytest.raises(ValidationError) as exc:
        _ensamblar(fuente_original={"id": "fuente-pdf-001", "tipo": "pdf"})
    assert "archivo_original" in str(exc.value)


def test_resumen_is_passed_through():
    assert _ensamblar().resumen == METADATOS["resumen"]


def test_tipo_documento_is_configurable():
    assert _ensamblar(tipo_documento="sintesis").tipo == "sintesis"
    assert _ensamblar().tipo == "fuente"


# --- Requirement: procesamiento / generacion (add-cli-layer) ----------------

PROCESAMIENTO = {
    "herramienta": "markitdown",
    "fecha_conversion": datetime.now(timezone.utc),
}
GENERACION = {
    "proveedor": "ollama",
    "modelo": "qwen3",
    "prompt_id": "metadata-extractor",
}


def test_procesamiento_and_generacion_are_preserved():
    doc = _ensamblar(procesamiento=dict(PROCESAMIENTO), generacion=dict(GENERACION))

    assert doc.procesamiento is not None
    assert doc.procesamiento.herramienta == "markitdown"
    assert doc.generacion is not None
    assert doc.generacion.proveedor == "ollama"
    assert doc.generacion.modelo == "qwen3"


def test_invalid_procesamiento_is_rejected():
    with pytest.raises(ValidationError):
        _ensamblar(procesamiento={"herramienta": "desconocida", "fecha_conversion": datetime.now(timezone.utc)})


def test_calcular_hash_archivo_matches_file_bytes(tmp_path):
    from core.ingestion.assembler import calcular_hash_archivo

    archivo = tmp_path / "datos.pdf"
    archivo.write_bytes(b"contenido binario")

    esperado = "sha256:" + hashlib.sha256(b"contenido binario").hexdigest()
    assert calcular_hash_archivo(str(archivo)) == esperado


def test_autor_reaches_document_and_source():
    metadatos = {**METADATOS, "autor": ["Friedrich A. Hayek"]}
    doc = _ensamblar(metadatos_propuestos=metadatos)
    assert doc.autor == ["Friedrich A. Hayek"]
    assert doc.fuentes[0].autor == ["Friedrich A. Hayek"]


def test_existing_source_autor_is_not_overwritten():
    metadatos = {**METADATOS, "autor": ["Autor Propuesto"]}
    fuente = {**FUENTE_PDF, "autor": ["Autor Original"]}
    doc = _ensamblar(metadatos_propuestos=metadatos, fuente_original=fuente)
    assert doc.autor == ["Autor Propuesto"]
    assert doc.fuentes[0].autor == ["Autor Original"]
    assert fuente["autor"] == ["Autor Original"]  # el dict del llamante no se muta
