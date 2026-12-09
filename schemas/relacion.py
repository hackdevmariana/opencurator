"""Pydantic schema for typed relationships between documents.

Spec: openspec/changes/add-link-command/specs/relacion-schema/spec.md
"""

from typing import Final, Literal, Optional

from pydantic import BaseModel, field_validator

#: Canonical relation types. The schema ``Literal`` below unpacks this tuple,
#: so this constant is the single source of truth for core and CLI.
TIPOS_RELACION: Final[tuple[str, ...]] = (
    "refuta",
    "apoya",
    "amplia",
    "cita",
    "contrasta",
    "influye",
    "depende_de",
)


class Relacion(BaseModel):
    """A typed link from the current document to another one.

    ``nota`` is the curator-facing annotation; ``origen``, ``estado`` and
    ``justificacion`` carry traceability (who proposed the link and in what
    validation state).
    """

    model_config = {"extra": "forbid"}

    destino: str  # required, non-empty document id
    tipo: Literal[*TIPOS_RELACION]
    nota: Optional[str] = None
    origen: Optional[Literal["manual", "ia", "importado"]] = None
    estado: Optional[Literal["propuesto", "verificado", "descartado"]] = None
    justificacion: Optional[str] = None

    @field_validator("destino")
    @classmethod
    def validar_destino(cls, valor: str) -> str:
        if not valor.strip():
            raise ValueError("destino no puede estar vacío")
        return valor
