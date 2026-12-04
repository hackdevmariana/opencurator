"""Pydantic schema for typed relationships between documents.

Spec: openspec/changes/add-metadata-schemas/specs/relacion-schema/spec.md
"""

from typing import Literal, Optional

from pydantic import BaseModel


class RelacionMetadata(BaseModel):
    """A typed relationship between the current document and another one."""

    model_config = {"extra": "forbid"}

    destino: str  # Document ID
    tipo: str  # e.g., "relacionado_con", "parte_de", "contradice"
    estado: Literal["sugerida", "confirmada", "rechazada"] = "sugerida"
    justificacion: Optional[str] = None
    origen: Literal["humano", "ia", "sistema"] = "ia"
