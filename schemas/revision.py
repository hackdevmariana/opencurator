"""Pydantic schemas for document revision and temporal validity governance.

Spec: openspec/changes/add-metadata-schemas/specs/revision-schema/spec.md
"""

import re
from datetime import date, datetime
from typing import Literal, Optional

from pydantic import BaseModel, field_validator

from .enums import EstadoRevision

_HASH_PATTERN = r"^sha256:[a-f0-9]{64}$"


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
