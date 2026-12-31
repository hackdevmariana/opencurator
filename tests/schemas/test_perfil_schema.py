"""Tests del schema ``PerfilDraft`` y ``ObraDraft``.

Spec: openspec/changes/add-queue-command/specs/perfil-schema/spec.md
"""

from __future__ import annotations

from datetime import datetime, timezone

import pytest
import yaml
from pydantic import ValidationError

from schemas.perfil import ObraDraft, PerfilDraft

AHORA = datetime(2026, 12, 25, 10, 0, tzinfo=timezone.utc)


def _datos(**cambios):
    base = {
        "entidad": "Charles Murray",
        "tipo": "autor",
        "estado": "pendiente_revision",
        "generado": AHORA,
        "origen": "queue",
    }
    base.update(cambios)
    return base


def test_valid_author_draft_frontmatter_is_accepted():
    draft = PerfilDraft.model_validate(
        _datos(
            variantes=["Murray"],
            obras=[{"titulo": "El apogeo del Capitalismo", "origen": "ia"}],
            contexto="anarcocapitalismo",
            candidatos_propuestos=["Charles Murray", "Murray Rothbard"],
        )
    )
    assert draft.entidad == "Charles Murray"
    assert draft.obras[0].titulo == "El apogeo del Capitalismo"
    assert draft.contexto == "anarcocapitalismo"
    assert draft.candidatos_propuestos == ["Charles Murray", "Murray Rothbard"]


def test_valid_obra_draft_carries_autor():
    draft = PerfilDraft.model_validate(
        _datos(tipo="obra", entidad="El apogeo del capitalismo", autor="Werner Sombart")
    )
    assert draft.autor == "Werner Sombart"


def test_autor_on_non_obra_draft_is_rejected():
    with pytest.raises(ValidationError, match="autor"):
        PerfilDraft.model_validate(_datos(tipo="autor", autor="Werner Sombart"))


def test_unknown_fields_are_rejected():
    with pytest.raises(ValidationError, match="extra_forbidden"):
        PerfilDraft.model_validate(_datos(estado_borrador="sí"))


@pytest.mark.parametrize(
    "clave", ["entidad", "tipo", "estado", "generado", "origen"]
)
def test_missing_required_fields_are_rejected(clave):
    datos = _datos()
    del datos[clave]
    with pytest.raises(ValidationError):
        PerfilDraft.model_validate(datos)


@pytest.mark.parametrize("campo,valor", [("entidad", "   "), ("titulo", "")])
def test_empty_strings_are_rejected(campo, valor):
    with pytest.raises(ValidationError):
        if campo == "entidad":
            PerfilDraft.model_validate(_datos(entidad=valor))
        else:
            ObraDraft(titulo=valor, origen="ia")


def test_to_frontmatter_round_trip_preserves_body():
    draft = PerfilDraft.model_validate(_datos())
    cuerpo = "<!-- aviso -->\n\n## Resumen\nTexto.\n"
    texto = draft.to_markdown(cuerpo)
    assert texto == draft.to_frontmatter() + "\n" + cuerpo
    fm = yaml.safe_load(texto.split("---")[1])
    assert fm["estado"] == "pendiente_revision"
    assert fm["origen"] == "queue"
    assert fm["generado"] == AHORA.isoformat().replace("+00:00", "Z") or fm["generado"] == AHORA.isoformat()
    PerfilDraft.model_validate(fm)


def test_verificacion_none_is_omitted_from_frontmatter():
    draft = PerfilDraft.model_validate(_datos())
    fm = yaml.safe_load(draft.to_frontmatter().split("---")[1])
    assert "verificacion" not in fm
    # byte-identical: default-None no introduce la clave
    texto = draft.to_frontmatter()
    assert "verificacion:" not in texto


def test_valid_verificacion_block_is_accepted():
    draft = PerfilDraft.model_validate(
        _datos(
            verificacion={
                "wikidata_qid": "Q172544",
                "verificado": True,
                "confianza": "alta",
                "fecha_verificacion": AHORA,
                "obras": [
                    {
                        "titulo": "Man, Economy, and State",
                        "wikidata_qid": "Q3285599",
                        "año": 1962,
                        "verificado": True,
                    }
                ],
            }
        )
    )
    assert draft.verificacion is not None
    assert draft.verificacion.wikidata_qid == "Q172544"
    fm = yaml.safe_load(draft.to_frontmatter().split("---")[1])
    assert fm["verificacion"]["verificado"] is True
    assert fm["verificacion"]["obras"][0]["titulo"] == "Man, Economy, and State"


def test_verificacion_unknown_field_rejected():
    with pytest.raises(ValidationError, match="extra_forbidden"):
        PerfilDraft.model_validate(
            _datos(
                verificacion={
                    "verificado": True,
                    "fecha_verificacion": AHORA,
                    "campo_inventado": "x",
                }
            )
        )


def test_verificacion_missing_verificado_rejected():
    with pytest.raises(ValidationError):
        PerfilDraft.model_validate(
            _datos(verificacion={"fecha_verificacion": AHORA, "wikidata_qid": "Q1"})
        )
