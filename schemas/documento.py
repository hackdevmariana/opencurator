"""Root schema: DocumentoMetadata.

Spec: openspec/changes/add-root-document-schema/specs/documento-schema/spec.md
Spec: openspec/changes/add-note-command/specs/documento-schema/spec.md
Normative reference: docs/DATA_MODEL.md (Root Model: DocumentoMetadata)
"""

import hashlib
import re
import unicodedata
from datetime import datetime
from typing import Final, List, Literal, Optional

import yaml
from pydantic import BaseModel, Field, field_validator, model_validator

from .enums import TipoDocumento
from .fuente import FuenteItem
from .procesamiento import GeneracionMetadata, ProcesamientoMetadata
from .relacion import Relacion
from .revision import RevisionMetadata, VigenciaMetadata

_SLUG_PATTERN = r"^[a-z0-9]+(-[a-z0-9]+)*$"
_HASH_PATTERN = r"^sha256:[a-f0-9]{64}$"

#: Normative levels of a ``criterio`` document (curator-authored normative
#: documents). Kept as a tuple so the schema, the CLI and the core share one
#: source of truth (the ``TIPOS_RELACION`` pattern).
NIVELES_CRITERIO: Final[tuple[str, ...]] = (
    "preferencia",
    "obligacion",
    "restriccion",
    "excepcion",
)


def slugificar(texto: str) -> str:
    """Return a consistent slug: lowercase, no accents, separators as '-'."""
    sin_tildes = "".join(
        caracter
        for caracter in unicodedata.normalize("NFD", texto.lower())
        if unicodedata.category(caracter) != "Mn"
    )
    return re.sub(r"[^a-z0-9]+", "-", sin_tildes).strip("-")


class DependenciaDocumento(BaseModel):
    """A dependency on another document (one ``basado_en`` entry)."""

    model_config = {"extra": "forbid"}

    documento_id: str
    hash_cuerpo: str  # SHA-256 of the exact version used as source

    @field_validator("documento_id")
    @classmethod
    def validar_documento_id(cls, v: str) -> str:
        if not re.match(_SLUG_PATTERN, v):
            raise ValueError(
                "documento_id must be a valid slug (lowercase, numbers, hyphens)"
            )
        return v

    @field_validator("hash_cuerpo")
    @classmethod
    def validar_hash_cuerpo(cls, v: str) -> str:
        if not re.match(_HASH_PATTERN, v):
            raise ValueError(
                f"Invalid hash format: '{v}'. Must be 'sha256:<64 hex chars>'"
            )
        return v


class Nota(BaseModel):
    """A short annotation attached to a document (one ``notas`` entry)."""

    model_config = {"extra": "forbid"}

    fecha: str  # ISO 8601 UTC timestamp
    contenido: str = Field(min_length=1)


class DocumentoMetadata(BaseModel):
    """Root metadata model of a document (frontmatter contract)."""

    model_config = {"extra": "forbid"}

    # Identity
    id: str
    titulo: str
    tipo: TipoDocumento
    version_esquema: str = "1.0"

    # Dates
    fecha_creacion: datetime  # ISO 8601 with timezone
    fecha_modificacion: datetime

    # Provenance
    fuentes: List[FuenteItem] = Field(..., min_length=1)

    # Dependencies
    basado_en: List[DependenciaDocumento] = Field(default_factory=list)

    # Processing & Generation
    procesamiento: Optional[ProcesamientoMetadata] = None
    generacion: Optional[GeneracionMetadata] = None

    # Classification
    tags: List[str] = Field(default_factory=list)
    resumen: Optional[str] = None
    autor: Optional[List[str]] = None
    conceptos: List[str] = Field(default_factory=list)
    entidades: List[str] = Field(default_factory=list)
    relaciones: List[Relacion] = Field(default_factory=list)

    # Criterion (curator-authored normative document: preference, obligation,
    # restriction or exception). Only valid when ``tipo == "criterio"``.
    nivel: Optional[Literal[*NIVELES_CRITERIO]] = None
    ambito: Optional[str] = None
    fecha_decision: Optional[datetime] = None

    # Notes
    notas: List[Nota] = Field(default_factory=list)

    # Chapter provenance (set when a document is split into chapters)
    libro_original: Optional[str] = None
    numero_capitulo: Optional[int] = Field(default=None, ge=1)

    # Governance
    revision: RevisionMetadata = Field(default_factory=RevisionMetadata)
    vigencia: VigenciaMetadata = Field(default_factory=VigenciaMetadata)

    # Integrity
    hash_cuerpo: Optional[str] = None  # SHA-256 of Markdown body (without frontmatter)

    @field_validator("id")
    @classmethod
    def validate_slug(cls, v: str) -> str:
        if not re.match(r'^[a-z0-9_-]+$', v):
            raise ValueError('ID must be a valid slug (lowercase, numbers, hyphens, underscores)')
        return v


    @field_validator("hash_cuerpo")
    @classmethod
    def validar_hash(cls, v: Optional[str]) -> Optional[str]:
        if v is not None and not re.match(_HASH_PATTERN, v):
            raise ValueError(
                f"Invalid hash format: '{v}'. Must be 'sha256:<64 hex chars>'"
            )
        return v

    @field_validator("ambito")
    @classmethod
    def validar_ambito(cls, v: Optional[str]) -> Optional[str]:
        if v is not None and not v.strip():
            raise ValueError("'ambito' no puede estar vacío")
        return v

    @model_validator(mode="after")
    def validar_estado_verificado(self):
        if self.revision.estado == "verificado":
            if not self.hash_cuerpo:
                raise ValueError("A verified document must have 'hash_cuerpo'")
            if not self.revision.hash_aprobado:
                raise ValueError(
                    "A verified document must have 'revision.hash_aprobado'"
                )
            if not self.revision.aprobado_por:
                raise ValueError(
                    "A verified document must have 'revision.aprobado_por'"
                )
        return self

    @model_validator(mode="after")
    def validar_campos_criterio(self):
        if self.tipo == "criterio":
            if self.nivel is None:
                raise ValueError(
                    "Un documento 'criterio' requiere 'nivel'; valores "
                    "permitidos: " + ", ".join(NIVELES_CRITERIO)
                )
            return self

        sobrantes = [
            nombre
            for nombre, valor in (
                ("nivel", self.nivel),
                ("ambito", self.ambito),
                ("fecha_decision", self.fecha_decision),
            )
            if valor is not None
        ]
        if sobrantes:
            raise ValueError(
                "Los campos de criterio solo se permiten con tipo 'criterio': "
                + ", ".join(sobrantes)
            )
        return self

    # Helper methods
    def to_frontmatter(self) -> str:
        data = self.model_dump(exclude_none=True, mode="json")
        return (
            "---\n"
            + yaml.safe_dump(
                data, sort_keys=False, allow_unicode=True, default_flow_style=False
            )
            + "---\n"
        )

    def to_markdown(self, cuerpo: str) -> str:
        return f"{self.to_frontmatter()}\n\n# {self.titulo}\n\n{cuerpo}"

    @classmethod
    def desde_markdown(cls, texto: str) -> "DocumentoMetadata":
        """Parse a Markdown document's YAML frontmatter into the root model.

        Missing frontmatter or invalid YAML raise ``ValueError``; field-level
        problems surface as Pydantic ``ValidationError``.
        """
        lineas = texto.splitlines()
        if not lineas or lineas[0].strip() != "---":
            raise ValueError("El documento no tiene frontmatter (---)")

        try:
            fin = next(
                indice
                for indice, linea in enumerate(lineas[1:], start=1)
                if linea.strip() == "---"
            )
        except StopIteration:
            raise ValueError("El frontmatter no tiene cierre (---)") from None

        bloque = "\n".join(lineas[1:fin])
        try:
            datos = yaml.safe_load(bloque)
        except yaml.YAMLError as exc:
            raise ValueError(f"El frontmatter no es YAML válido: {exc}") from exc

        if not isinstance(datos, dict):
            raise ValueError("El frontmatter debe ser un objeto YAML")

        return cls.model_validate(datos)

    @staticmethod
    def generar_id(titulo: str) -> str:
        return slugificar(titulo)[:60].strip("-")

    @staticmethod
    def calcular_hash(texto: str) -> str:
        return "sha256:" + hashlib.sha256(texto.strip().encode("utf-8")).hexdigest()
