"""Tests for the relacion-schema specification.

Spec: openspec/changes/add-link-command/specs/relacion-schema/spec.md
"""

import pytest
from pydantic import ValidationError

from schemas.relacion import TIPOS_RELACION, Relacion

TIPOS = ("refuta", "apoya", "amplia", "cita", "contrasta", "influye", "depende_de")


def test_unknown_field_is_rejected():
    with pytest.raises(ValidationError) as exc:
        Relacion(destino="escuela-salamanca", tipo="apoya", peso=1)
    assert "Extra inputs are not permitted" in str(exc.value)


def test_minimal_valid_relationship():
    rel = Relacion(destino="escuela-salamanca", tipo="apoya")
    assert rel.nota is None
    assert rel.justificacion is None
    assert rel.origen is None
    assert rel.estado is None


def test_missing_destino_is_rejected():
    with pytest.raises(ValidationError) as exc:
        Relacion(tipo="apoya")
    assert "Field required" in str(exc.value)


@pytest.mark.parametrize("vacio", ["", "   "])
def test_empty_destino_is_rejected(vacio: str):
    with pytest.raises(ValidationError, match="destino no puede estar vacío"):
        Relacion(destino=vacio, tipo="apoya")


def test_tipos_relacion_matches_the_canonical_literal():
    assert TIPOS_RELACION == TIPOS


@pytest.mark.parametrize("tipo", TIPOS)
def test_valid_tipo_is_accepted(tipo: str):
    assert Relacion(destino="x", tipo=tipo).tipo == tipo


def test_invalid_tipo_is_rejected():
    with pytest.raises(ValidationError) as exc:
        Relacion(destino="x", tipo="relacionado_con")
    message = str(exc.value)
    for permitido in TIPOS:
        assert permitido in message


def test_default_estado_is_none():
    assert Relacion(destino="x", tipo="apoya").estado is None


def test_valid_estado_is_accepted():
    rel = Relacion(destino="x", tipo="apoya", estado="verificado")
    assert rel.estado == "verificado"


def test_invalid_estado_is_rejected():
    with pytest.raises(ValidationError) as exc:
        Relacion(destino="x", tipo="apoya", estado="pendiente")
    message = str(exc.value)
    for allowed in ("propuesto", "verificado", "descartado"):
        assert allowed in message


def test_default_origen_is_none():
    assert Relacion(destino="x", tipo="apoya").origen is None


def test_valid_origen_is_accepted():
    rel = Relacion(destino="x", tipo="apoya", origen="manual")
    assert rel.origen == "manual"


def test_invalid_origen_is_rejected():
    with pytest.raises(ValidationError) as exc:
        Relacion(destino="x", tipo="apoya", origen="robot")
    message = str(exc.value)
    for allowed in ("manual", "ia", "importado"):
        assert allowed in message


def test_nota_and_justificacion_are_preserved():
    rel = Relacion(
        destino="x",
        tipo="refuta",
        nota="ver cap. 3",
        justificacion="El autor lo afirma en la introducción.",
    )
    assert rel.nota == "ver cap. 3"
    assert rel.justificacion == "El autor lo afirma en la introducción."
