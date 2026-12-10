"""Tests for the documento-schema specification.

Spec: openspec/changes/add-root-document-schema/specs/documento-schema/spec.md
"""

import re
from datetime import datetime, timezone

import pytest
import yaml
from pydantic import ValidationError

from schemas.documento import DependenciaDocumento, DocumentoMetadata
from schemas.fuente import FuenteItem

VALID_HASH = "sha256:" + "a" * 64
VALID_HASH_B = "sha256:" + "b" * 64
NOW = datetime(2026, 12, 4, 10, 30, tzinfo=timezone.utc)
SLUG_PATTERN = r"^[a-z0-9]+(-[a-z0-9]+)*$"
HASH_PATTERN = r"^sha256:[a-f0-9]{64}$"


def _payload(**overrides):
    data = {
        "id": "escuela-salamanca",
        "titulo": "La Escuela de Salamanca",
        "tipo": "fuente",
        "fecha_creacion": NOW,
        "fecha_modificacion": NOW,
        "fuentes": [
            {
                "id": "fuente-libro-vitoria-001",
                "tipo": "libro",
                "titulo": "Relectio de Indis",
                "autor": ["Francisco de Vitoria"],
            }
        ],
    }
    data.update(overrides)
    return data


def _minima(**overrides) -> DocumentoMetadata:
    return DocumentoMetadata(**_payload(**overrides))


# --- Requirement: reject unknown fields -------------------------------------


def test_unknown_field_is_rejected():
    with pytest.raises(ValidationError) as exc:
        _minima(autor_vista="ana")
    assert "Extra inputs are not permitted" in str(exc.value)


# --- Requirement: identity fields and version_esquema -----------------------


def test_default_version_esquema():
    assert _minima().version_esquema == "1.0"


def test_missing_titulo_is_rejected():
    payload = _payload()
    payload.pop("titulo")
    with pytest.raises(ValidationError) as exc:
        DocumentoMetadata(**payload)
    assert "Field required" in str(exc.value)


# --- Requirement: id MUST be a valid slug ----------------------------------


def test_valid_slug_is_accepted():
    assert _minima().id == "escuela-salamanca"


def test_invalid_slug_is_rejected():
    with pytest.raises(ValidationError) as exc:
        _minima(id="Escuela de Salamanca")
    assert "valid slug" in str(exc.value)


# --- Requirement: dates are required datetimes -----------------------------


def test_missing_fecha_creacion_is_rejected():
    payload = _payload()
    payload.pop("fecha_creacion")
    with pytest.raises(ValidationError) as exc:
        DocumentoMetadata(**payload)
    assert "Field required" in str(exc.value)


# --- Requirement: fuentes non-empty list of FuenteItem ---------------------


def test_single_valid_source_is_accepted():
    doc = _minima()
    assert len(doc.fuentes) == 1
    assert isinstance(doc.fuentes[0], FuenteItem)


def test_empty_fuentes_is_rejected():
    with pytest.raises(ValidationError) as exc:
        _minima(fuentes=[])
    assert "at least 1 item" in str(exc.value)


def test_invalid_nested_source_is_rejected():
    with pytest.raises(ValidationError) as exc:
        _minima(fuentes=[{"id": "fuente-pdf-001", "tipo": "pdf"}])
    assert "archivo_original" in str(exc.value)


# --- Requirement: basado_en entries ----------------------------------------


def test_valid_synthesis_with_basado_en():
    doc = _minima(
        tipo="sintesis",
        basado_en=[
            {"documento_id": "escuela-salamanca", "hash_cuerpo": VALID_HASH_B}
        ],
    )
    assert doc.tipo == "sintesis"
    assert len(doc.basado_en) == 1
    assert isinstance(doc.basado_en[0], DependenciaDocumento)
    assert doc.basado_en[0].documento_id == "escuela-salamanca"
    assert doc.basado_en[0].hash_cuerpo == VALID_HASH_B


def test_empty_basado_en_defaults():
    assert _minima().basado_en == []


def test_invalid_hash_in_basado_en_is_rejected():
    with pytest.raises(ValidationError) as exc:
        _minima(
            basado_en=[
                {"documento_id": "escuela-salamanca", "hash_cuerpo": "sha256:xyz"}
            ]
        )
    assert "Invalid hash format" in str(exc.value)


# --- Requirement: procesamiento and generacion are optional ----------------


def test_document_without_processing_or_generation():
    doc = _minima()
    assert doc.procesamiento is None
    assert doc.generacion is None


def test_document_with_processing_and_generation():
    doc = _minima(
        procesamiento={"herramienta": "marker", "fecha_conversion": NOW},
        generacion={"proveedor": "ollama", "modelo": "qwen3"},
    )
    assert doc.procesamiento.herramienta == "marker"
    assert doc.generacion.proveedor == "ollama"
    assert doc.generacion.modelo == "qwen3"


# --- Requirement: classification lists and typed relations -----------------


def test_classification_defaults_are_empty():
    doc = _minima()
    assert doc.tags == []
    assert doc.conceptos == []
    assert doc.relaciones == []


def test_invalid_nested_relation_is_rejected():
    with pytest.raises(ValidationError) as exc:
        _minima(
            relaciones=[{"destino": "otra-escuela", "tipo": "relacionado_con"}]
        )
    message = str(exc.value)
    for allowed in ("refuta", "apoya", "amplia", "cita", "contrasta", "influye", "depende_de"):
        assert allowed in message


# --- Requirement: optional resumen field ------------------------------------


def test_resumen_defaults_to_none():
    assert _minima().resumen is None


def test_proposed_resumen_is_preserved():
    doc = _minima(resumen="Análisis del pensamiento de la Escuela de Salamanca.")
    assert doc.resumen == "Análisis del pensamiento de la Escuela de Salamanca."


def test_non_string_resumen_is_rejected():
    with pytest.raises(ValidationError):
        _minima(resumen=["no", "es", "un", "string"])


# --- Requirement: governance defaults --------------------------------------


def test_governance_defaults_are_applied():
    doc = _minima()
    assert doc.revision.estado == "borrador"
    assert doc.vigencia.estado == "vigente"


# --- Requirement: hash_cuerpo format ---------------------------------------


def test_valid_hash_cuerpo_is_accepted():
    doc = _minima(hash_cuerpo=VALID_HASH)
    assert doc.hash_cuerpo == VALID_HASH


def test_malformed_hash_cuerpo_is_rejected():
    with pytest.raises(ValidationError) as exc:
        _minima(hash_cuerpo="abc123")
    assert "Invalid hash format" in str(exc.value)


# --- Requirement: verified documents MUST be fully approved -----------------


def test_verified_without_hash_cuerpo_is_rejected():
    with pytest.raises(ValidationError) as exc:
        _minima(
            revision={
                "estado": "verificado",
                "aprobado_por": "ana",
                "hash_aprobado": VALID_HASH,
            }
        )
    assert "must have 'hash_cuerpo'" in str(exc.value)


def test_verified_without_hash_aprobado_is_rejected():
    with pytest.raises(ValidationError) as exc:
        _minima(
            hash_cuerpo=VALID_HASH,
            revision={"estado": "verificado", "aprobado_por": "ana"},
        )
    assert "must have 'revision.hash_aprobado'" in str(exc.value)


def test_verified_without_aprobado_por_is_rejected():
    with pytest.raises(ValidationError) as exc:
        _minima(
            hash_cuerpo=VALID_HASH,
            revision={"estado": "verificado", "hash_aprobado": VALID_HASH},
        )
    assert "must have 'revision.aprobado_por'" in str(exc.value)


def test_fully_verified_document_is_accepted():
    doc = _minima(
        hash_cuerpo=VALID_HASH,
        revision={
            "estado": "verificado",
            "aprobado_por": "ana",
            "hash_aprobado": VALID_HASH,
        },
    )
    assert doc.revision.estado == "verificado"
    assert doc.revision.aprobado_por == "ana"
    assert doc.revision.hash_aprobado == VALID_HASH
    assert doc.hash_cuerpo == VALID_HASH


# --- Requirement: helper methods -------------------------------------------


def test_generar_id_produces_valid_slug():
    generado = DocumentoMetadata.generar_id("La Escuela de Salamanca")
    assert generado == "la-escuela-de-salamanca"
    assert re.match(SLUG_PATTERN, generado)


def test_calcular_hash_produces_sha256_format():
    assert re.match(HASH_PATTERN, DocumentoMetadata.calcular_hash("contenido"))


def test_markdown_roundtrips_through_frontmatter():
    doc = _minima(hash_cuerpo=VALID_HASH, tags=["historia"])
    markdown = doc.to_markdown("Cuerpo del documento.")

    assert markdown.startswith("---\n")
    assert "# La Escuela de Salamanca" in markdown
    assert "Cuerpo del documento." in markdown

    _, frontmatter, _rest = markdown.split("---\n", 2)
    data = yaml.safe_load(frontmatter)
    reconstruido = DocumentoMetadata(**data)

    assert reconstruido.id == doc.id
    assert reconstruido.titulo == doc.titulo
    assert reconstruido.tipo == doc.tipo
    assert reconstruido.revision.estado == doc.revision.estado
    assert reconstruido.vigencia.estado == doc.vigencia.estado
    assert reconstruido.hash_cuerpo == doc.hash_cuerpo
    assert reconstruido.tags == doc.tags
    assert reconstruido.fuentes[0].id == doc.fuentes[0].id


# --- Requirement: desde_markdown -------------------------------------------


def test_desde_markdown_roundtrips_through_frontmatter():
    doc = _minima(hash_cuerpo=VALID_HASH, tags=["historia"])
    markdown = doc.to_markdown("Cuerpo del documento.")

    reconstruido = DocumentoMetadata.desde_markdown(markdown)

    assert reconstruido.id == doc.id
    assert reconstruido.titulo == doc.titulo
    assert reconstruido.tipo == doc.tipo
    assert reconstruido.revision.estado == doc.revision.estado
    assert reconstruido.vigencia.estado == doc.vigencia.estado
    assert reconstruido.hash_cuerpo == doc.hash_cuerpo
    assert reconstruido.tags == doc.tags
    assert reconstruido.fuentes[0].id == doc.fuentes[0].id


def test_desde_markdown_without_frontmatter_raises():
    with pytest.raises(ValueError):
        DocumentoMetadata.desde_markdown("# Solo cuerpo\n\nSin frontmatter.")


def test_desde_markdown_with_invalid_yaml_raises():
    texto = "---\ntitulo: [sin cerrar\n---\n\n# Cuerpo\n"
    with pytest.raises(ValueError):
        DocumentoMetadata.desde_markdown(texto)


def test_generar_id_removes_accents():
    assert DocumentoMetadata.generar_id("Notificación Inicial") == "notificacion-inicial"
    assert DocumentoMetadata.generar_id("Ética y Libertad Económica") == (
        "etica-y-libertad-economica"
    )


# --- Requirement: optional autor -------------------------------------------


def test_autor_defaults_to_none_and_is_omitted_from_frontmatter():
    doc = _minima()
    assert doc.autor is None
    datos = yaml.safe_load(doc.to_frontmatter().strip("-\n"))
    assert "autor" not in datos


def test_autor_roundtrips_through_frontmatter():
    doc = _minima(autor=["Friedrich A. Hayek", "Murray N. Rothbard"])
    leido = DocumentoMetadata.desde_markdown(doc.to_markdown("# Cuerpo"))
    assert leido.autor == ["Friedrich A. Hayek", "Murray N. Rothbard"]


def test_non_list_autor_is_rejected():
    with pytest.raises(ValidationError):
        _minima(autor="Friedrich A. Hayek")


# --- Requirement: notas list of Nota records -------------------------------


def test_notas_defaults_to_empty_list():
    assert _minima().notas == []


def test_nota_roundtrips_through_frontmatter():
    doc = _minima(
        notas=[
            {"fecha": "2026-12-08T10:00:00+00:00", "contenido": "revisar página 12"},
            {"fecha": "2026-12-08T11:00:00+00:00", "contenido": "contrastar fuente"},
        ]
    )
    leido = DocumentoMetadata.desde_markdown(doc.to_markdown("# Cuerpo"))
    assert [(nota.fecha, nota.contenido) for nota in leido.notas] == [
        ("2026-12-08T10:00:00+00:00", "revisar página 12"),
        ("2026-12-08T11:00:00+00:00", "contrastar fuente"),
    ]


def test_empty_note_content_is_rejected():
    with pytest.raises(ValidationError) as exc:
        _minima(notas=[{"fecha": "2026-12-08T10:00:00+00:00", "contenido": ""}])
    assert "at least 1 character" in str(exc.value)


def test_unknown_note_fields_are_rejected():
    with pytest.raises(ValidationError) as exc:
        _minima(
            notas=[
                {
                    "fecha": "2026-12-08T10:00:00+00:00",
                    "contenido": "algo",
                    "autor": "ana",
                }
            ]
        )
    assert "Extra inputs are not permitted" in str(exc.value)


# --- Requirement: optional chapter provenance fields ------------------------


def test_chapter_provenance_defaults_to_none():
    doc = _minima()
    assert doc.libro_original is None
    assert doc.numero_capitulo is None


def test_chapter_provenance_round_trips_through_markdown():
    doc = _minima(libro_original="la-accion-humana", numero_capitulo=3)

    recuperado = DocumentoMetadata.desde_markdown(doc.to_markdown("Cuerpo."))

    assert recuperado.libro_original == "la-accion-humana"
    assert recuperado.numero_capitulo == 3


def test_chapter_number_below_one_is_rejected():
    with pytest.raises(ValidationError) as exc:
        _minima(numero_capitulo=0)
    assert "greater than or equal to 1" in str(exc.value)


def test_unknown_chapter_field_is_still_rejected():
    with pytest.raises(ValidationError) as exc:
        _minima(capitulo_padre="x")
    assert "Extra inputs are not permitted" in str(exc.value)


# --- Requirement: criterion documents declare a normative level ------------


def test_criterion_with_level_is_accepted():
    doc = _minima(tipo="criterio", nivel="preferencia")

    assert doc.tipo == "criterio"
    assert doc.nivel == "preferencia"
    assert doc.ambito is None
    assert doc.fecha_decision is None


def test_criterion_with_ambito_and_fecha_decision_is_accepted():
    doc = _minima(
        tipo="criterio",
        nivel="obligacion",
        ambito="personal",
        fecha_decision=NOW,
    )

    assert doc.ambito == "personal"
    assert doc.fecha_decision == NOW


def test_criterion_without_nivel_is_rejected():
    with pytest.raises(ValidationError) as exc:
        _minima(tipo="criterio")
    message = str(exc.value)
    assert "nivel" in message
    for nivel in ("preferencia", "obligacion", "restriccion", "excepcion"):
        assert nivel in message


def test_criterion_fields_on_another_type_are_rejected():
    with pytest.raises(ValidationError) as exc:
        _minima(tipo="fuente", nivel="obligacion")
    assert "nivel" in str(exc.value)


def test_criterion_ambito_on_another_type_is_rejected():
    with pytest.raises(ValidationError) as exc:
        _minima(tipo="fuente", ambito="personal")
    message = str(exc.value)
    assert "ambito" in message
    assert "solo se permiten con tipo 'criterio'" in message


def test_invalid_criterion_level_is_rejected():
    with pytest.raises(ValidationError) as exc:
        _minima(tipo="criterio", nivel="vital")
    assert "preferencia" in str(exc.value)


def test_empty_criterion_ambito_is_rejected():
    with pytest.raises(ValidationError) as exc:
        _minima(tipo="criterio", nivel="restriccion", ambito="   ")
    assert "ambito" in str(exc.value)


def test_existing_documents_without_criterion_fields_stay_unchanged():
    doc = _minima()
    datos = yaml.safe_load(doc.to_frontmatter().strip("-\n"))

    assert "nivel" not in datos
    assert "ambito" not in datos
    assert "fecha_decision" not in datos

