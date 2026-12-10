"""Pydantic schemas for document revision and temporal validity governance.

Spec: openspec/changes/add-metadata-schemas/specs/revision-schema/spec.md
Spec: openspec/changes/2026-12-10-add-vigencia-tracing/specs/revision-schema/spec.md
"""

import re
from datetime import date, datetime
from typing import Final, Literal, Optional

from pydantic import BaseModel, field_validator, model_validator

from .enums import EstadoRevision

_HASH_PATTERN = r"^sha256:[a-f0-9]{64}$"

#: Confidence levels of a verification trace (``sin_verificar`` covers expired
#: documents that were never verified). Kept as a tuple so the schema and the
#: CLI share one source of truth (the ``TIPOS_RELACION`` pattern).
NIVELES_CONFIANZA: Final[tuple[str, ...]] = (
    "alto",
    "medio",
    "bajo",
    "sin_verificar",
)

#: Levels the user may claim when verifying (``sin_verificar`` is derived).
NIVELES_CONFIANZA_VERIFICACION: Final[tuple[str, ...]] = ("alto", "medio", "bajo")


class RevisionMetadata(BaseModel):
    """Governance and approval state of a document."""

    model_config = {"extra": "forbid"}

    estado: EstadoRevision = "borrador"
    revisado_por: Optional[str] = None
    fecha_revision: Optional[datetime] = None
    aprobado_por: Optional[str] = None
    fecha_aprobacion: Optional[datetime] = None
    hash_aprobado: Optional[str] = None  # SHA-256 of approved content + metadata
    notas: Optional[str] = None

    @field_validator("hash_aprobado")
    @classmethod
    def validar_hash_aprobado(cls, v: Optional[str]) -> Optional[str]:
        if v is not None and not re.match(_HASH_PATTERN, v):
            raise ValueError(
                f"Invalid hash format: '{v}'. Must be 'sha256:<64 hex chars>'"
            )
        return v


class VigenciaMetadata(BaseModel):
    """Temporal validity state, independent from the revision state."""

    model_config = {"extra": "forbid"}

    estado: Literal["vigente", "requiere_revision", "obsoleto"] = "vigente"
    fecha_revision_recomendada: Optional[date] = None
    motivo: Optional[str] = None

    # Verification trace (all optional; absent on legacy documents).
    fecha_verificacion: Optional[datetime] = None
    verificado_por: Optional[str] = None
    fuente_verificacion: Optional[str] = None
    nivel_confianza: Optional[Literal[*NIVELES_CONFIANZA]] = None
    caduca_en: Optional[datetime] = None

    @field_validator("verificado_por")
    @classmethod
    def validar_verificado_por(cls, v: Optional[str]) -> Optional[str]:
        if v is not None and not v.strip():
            raise ValueError("'verificado_por' no puede estar vacío")
        return v

    @model_validator(mode="after")
    def validar_trazabilidad(self) -> "VigenciaMetadata":
        """A tracing claim on a ``vigente`` document requires its date.

        Only applies when the block carries at least one tracing field, so
        legacy documents (just ``{estado: vigente}``) keep validating.
        """
        if (
            self.estado == "vigente"
            and self.fecha_verificacion is None
            and any(
                campo is not None
                for campo in (
                    self.verificado_por,
                    self.fuente_verificacion,
                    self.nivel_confianza,
                    self.caduca_en,
                )
            )
        ):
            raise ValueError(
                "Un documento 'vigente' con datos de trazabilidad requiere "
                "'fecha_verificacion'"
            )
        return self
