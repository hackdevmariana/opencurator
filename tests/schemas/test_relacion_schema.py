"""Tests for the relacion-schema specification.

Spec: openspec/changes/add-metadata-schemas/specs/relacion-schema/spec.md
"""

import pytest
from pydantic import ValidationError

from schemas.relacion import RelacionMetadata


def test_unknown_field_is_rejected():
    with pytest.raises(ValidationError) as exc:
        RelacionMetadata(destino="escuela-salamanca", tipo="relacionado_con", peso=1)
    assert "Extra inputs are not permitted" in str(exc.value)


def test_minimal_valid_relationship():
    rel = RelacionMetadata(destino="escuela-salamanca", tipo="relacionado_con")
    assert rel.justificacion is None


def test_missing_destino_is_rejected():
    with pytest.raises(ValidationError) as exc:
        RelacionMetadata(tipo="relacionado_con")
    assert "Field required" in str(exc.value)


def test_default_estado_is_sugerida():
    rel = RelacionMetadata(destino="x", tipo="relacionado_con")
    assert rel.estado == "sugerida"


def test_valid_estado_is_accepted():
    rel = RelacionMetadata(destino="x", tipo="relacionado_con", estado="confirmada")
    assert rel.estado == "confirmada"


def test_invalid_estado_is_rejected():
    with pytest.raises(ValidationError) as exc:
        RelacionMetadata(destino="x", tipo="relacionado_con", estado="pendiente")
    message = str(exc.value)
    for allowed in ("sugerida", "confirmada", "rechazada"):
        assert allowed in message


def test_default_origen_is_ia():
    rel = RelacionMetadata(destino="x", tipo="relacionado_con")
    assert rel.origen == "ia"


def test_invalid_origen_is_rejected():
    with pytest.raises(ValidationError) as exc:
        RelacionMetadata(destino="x", tipo="relacionado_con", origen="robot")
    message = str(exc.value)
    for allowed in ("humano", "ia", "sistema"):
        assert allowed in message
