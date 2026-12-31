"""Schema Pydantic para borradores de perfil generados por ``oc queue``.

Spec: openspec/changes/add-queue-command/specs/perfil-schema/spec.md
"""

from __future__ import annotations

from datetime import datetime
from typing import Literal

import yaml
from pydantic import BaseModel, Field, field_validator, model_validator

TIPOS_PERFIL_DRAFT: tuple[str, ...] = ("autor", "obra", "concepto")
FRAMEWORKS_CUMPLIMIENTO: tuple[str, ...] = ("none", "fjhsb", "custom")


class ObraVerificada(BaseModel):
    """Resultado de verificación externa de una obra (anidado en verificacion).

    Spec: openspec/changes/add-verification-module/specs/perfil-schema/spec.md
    """

    model_config = {"extra": "forbid"}

    titulo: str = Field(min_length=1)
    verificado: bool
    wikidata_qid: str | None = None
    año: int | None = None
    isbn: str | None = None
    razon: str | None = None
    marcado_como: str | None = None

    @field_validator("titulo")
    @classmethod
    def validar_titulo(cls, v: str) -> str:
        limpio = v.strip()
        if not limpio:
            raise ValueError("'titulo' no puede estar vacío")
        return limpio


class VerificacionDraft(BaseModel):
    """Bloque de verificación externa anidado en un borrador de perfil.

    Spec: openspec/changes/add-verification-module/specs/perfil-schema/spec.md
    """

    model_config = {"extra": "forbid"}

    verificado: bool
    fecha_verificacion: datetime
    wikidata_qid: str | None = None
    confianza: Literal["alta", "media"] | None = None
    razon: (
        Literal[
            "verificacion_pendiente",
            "sin_conexion",
            "error_api",
            "entidad_no_encontrada_en_wikidata",
            "candidatos_ambiguos",
            "autor_no_resuelto_para_crossref",
        ]
        | None
    ) = None
    candidatos_wikidata: list[str] = Field(default_factory=list)
    obras_no_verificadas: bool = False
    obras: list[ObraVerificada] = Field(default_factory=list)


class ObraDraft(BaseModel):
    """Obra propuesta por el LLM en un borrador de perfil."""

    model_config = {"extra": "forbid"}

    titulo: str = Field(min_length=1)
    origen: Literal["ia"] = "ia"

    @field_validator("titulo")
    @classmethod
    def validar_titulo(cls, v: str) -> str:
        limpio = v.strip()
        if not limpio:
            raise ValueError("'titulo' no puede estar vacío")
        return limpio


class PerfilDraft(BaseModel):
    """Frontmatter validado de un borrador de perfil en staging."""

    model_config = {"extra": "forbid"}

    entidad: str = Field(min_length=1)
    tipo: Literal["autor", "obra", "concepto"]
    estado: Literal["pendiente_revision"]
    generado: datetime
    origen: Literal["queue"]
    obras: list[ObraDraft] = Field(default_factory=list)
    variantes: list[str] = Field(default_factory=list)
    autor: str | None = None
    candidatos_propuestos: list[str] = Field(default_factory=list)
    contexto: str | None = None
    verificacion: VerificacionDraft | None = None

    @field_validator("entidad")
    @classmethod
    def validar_entidad(cls, v: str) -> str:
        limpio = v.strip()
        if not limpio:
            raise ValueError("'entidad' no puede estar vacía")
        return limpio

    @model_validator(mode="after")
    def validar_autor_solo_obra(self) -> "PerfilDraft":
        if self.autor is not None and self.tipo != "obra":
            raise ValueError("'autor' solo puede declararse en borradores de tipo 'obra'")
        return self

    def to_frontmatter(self) -> str:
        """Serializa el frontmatter YAML (``generado`` como ISO UTC string)."""
        datos = self.model_dump(exclude_none=True, mode="json")
        return (
            "---\n"
            + yaml.safe_dump(
                datos, sort_keys=False, allow_unicode=True, default_flow_style=False
            )
            + "---\n"
        )

    def to_markdown(self, cuerpo: str) -> str:
        """Compone frontmatter + cuerpo preservando el cuerpo byte a byte."""
        return f"{self.to_frontmatter()}\n{cuerpo}"
