"""Tests for ensamblar_documento.

Spec: openspec/changes/add-ingestion-core/specs/core-ingestion/spec.md
"""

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
