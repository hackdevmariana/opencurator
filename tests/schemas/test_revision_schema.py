"""Tests for the revision-schema specification.

Spec: openspec/changes/add-metadata-schemas/specs/revision-schema/spec.md
"""

from datetime import date, datetime, timezone

import pytest
from pydantic import ValidationError

from schemas.revision import RevisionMetadata, VigenciaMetadata

VALID_HASH = "sha256:" + "a" * 64


def test_revision_unknown_field_is_rejected():
    with pytest.raises(ValidationError) as exc:
        RevisionMetadata(validado=True)
    assert "Extra inputs are not permitted" in str(exc.value)


def test_default_estado_is_borrador():
    assert RevisionMetadata().estado == "borrador"


def test_invalid_revision_state_is_rejected():
    with pytest.raises(ValidationError) as exc:
        RevisionMetadata(estado="obsoleto")
    message = str(exc.value)
    for allowed in ("borrador", "pendiente_revision", "verificado", "rechazado"):
        assert allowed in message


def test_valid_hash_is_accepted():
    rev = RevisionMetadata(hash_aprobado=VALID_HASH)
    assert rev.hash_aprobado == VALID_HASH


def test_null_hash_is_accepted():
    assert RevisionMetadata(hash_aprobado=None).hash_aprobado is None


def test_malformed_hash_is_rejected():
    with pytest.raises(ValidationError) as exc:
        RevisionMetadata(hash_aprobado="sha256:xyz")
    assert "Invalid hash format" in str(exc.value)


def test_empty_revision_record_is_valid():
    rev = RevisionMetadata()
    optional_fields = (
        "revisado_por",
        "fecha_revision",
        "aprobado_por",
        "fecha_aprobacion",
        "hash_aprobado",
        "notas",
    )
    for field in optional_fields:
        assert getattr(rev, field) is None


def test_full_approval_record_is_valid():
    approved_at = datetime(2026, 12, 5, 10, 0, tzinfo=timezone.utc)
    rev = RevisionMetadata(
        estado="verificado",
        revisado_por="ana",
        aprobado_por="luis",
        fecha_aprobacion=approved_at,
        hash_aprobado=VALID_HASH,
    )
    assert rev.estado == "verificado"
    assert rev.revisado_por == "ana"
    assert rev.aprobado_por == "luis"
    assert rev.fecha_aprobacion == approved_at
    assert rev.hash_aprobado == VALID_HASH


def test_vigencia_unknown_field_is_rejected():
    with pytest.raises(ValidationError) as exc:
        VigenciaMetadata(caducidad="2027")
    assert "Extra inputs are not permitted" in str(exc.value)


def test_default_vigencia_estado_is_vigente():
    assert VigenciaMetadata().estado == "vigente"


def test_invalid_vigencia_state_is_rejected():
    with pytest.raises(ValidationError) as exc:
        VigenciaMetadata(estado="verificado")
    message = str(exc.value)
    for allowed in ("vigente", "requiere_revision", "obsoleto"):
        assert allowed in message


def test_verified_but_obsolete_document():
    rev = RevisionMetadata(
        estado="verificado", aprobado_por="ana", hash_aprobado=VALID_HASH
    )
    vig = VigenciaMetadata(estado="obsoleto")
    assert rev.estado == "verificado"
    assert vig.estado == "obsoleto"


def test_recommended_date_is_accepted():
    vig = VigenciaMetadata(fecha_revision_recomendada="2027-01-01")
    assert vig.fecha_revision_recomendada == date(2027, 1, 1)


def test_invalid_date_type_is_rejected():
    with pytest.raises(ValidationError):
        VigenciaMetadata(fecha_revision_recomendada="pronto")


# ---------------------------------------------------------------------------
# vigencia tracing (spec: add-vigencia-tracing)
# ---------------------------------------------------------------------------


def test_tracing_fields_are_accepted_and_preserved():
    verificado = datetime(2026, 12, 1, 10, 0, tzinfo=timezone.utc)
    caduca = datetime(2027, 12, 1, tzinfo=timezone.utc)
    vig = VigenciaMetadata(
        fecha_verificacion=verificado,
        verificado_por="luis",
        fuente_verificacion="https://ejemplo.org/fuente",
        nivel_confianza="alto",
        caduca_en=caduca,
    )
    assert vig.fecha_verificacion == verificado
    assert vig.verificado_por == "luis"
    assert vig.fuente_verificacion == "https://ejemplo.org/fuente"
    assert vig.nivel_confianza == "alto"
    assert vig.caduca_en == caduca


def test_tracing_fields_default_to_none():
    vig = VigenciaMetadata()
    for campo in (
        "fecha_verificacion",
        "verificado_por",
        "fuente_verificacion",
        "nivel_confianza",
        "caduca_en",
    ):
        assert getattr(vig, campo) is None


def test_invalid_nivel_confianza_is_rejected():
    with pytest.raises(ValidationError) as exc:
        VigenciaMetadata(nivel_confianza="altisimo")
    message = str(exc.value)
    for allowed in ("alto", "medio", "bajo", "sin_verificar"):
        assert allowed in message


def test_legacy_vigencia_without_tracing_validates():
    vig = VigenciaMetadata(estado="vigente")
    assert vig.fecha_verificacion is None
    assert vig.nivel_confianza is None


def test_vigente_with_tracing_and_no_fecha_is_rejected():
    with pytest.raises(ValidationError) as exc:
        VigenciaMetadata(nivel_confianza="alto")
    assert "fecha_verificacion" in str(exc.value)


def test_caduca_en_alone_does_not_justify_vigente():
    with pytest.raises(ValidationError) as exc:
        VigenciaMetadata(caduca_en=datetime(2027, 1, 1, tzinfo=timezone.utc))
    assert "fecha_verificacion" in str(exc.value)


def test_vigente_with_fecha_and_tracing_is_accepted():
    vig = VigenciaMetadata(
        fecha_verificacion=datetime(2026, 12, 1, tzinfo=timezone.utc),
        fuente_verificacion="libro",
    )
    assert vig.fuente_verificacion == "libro"


def test_obsoleto_keeps_tracing_without_fecha():
    vig = VigenciaMetadata(estado="obsoleto", verificado_por="luis")
    assert vig.verificado_por == "luis"
    assert vig.fecha_verificacion is None


def test_blank_verificado_por_is_rejected():
    with pytest.raises(ValidationError):
        VigenciaMetadata(verificado_por="   ")
