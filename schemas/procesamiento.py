"""Pydantic schemas for document conversion and LLM generation traceability.

Spec: openspec/changes/add-metadata-schemas/specs/procesamiento-schema/spec.md
"""

from datetime import datetime
from typing import Any, Dict, Optional

from pydantic import BaseModel

from .enums import HerramientaConversion


class ProcesamientoMetadata(BaseModel):
    """Technical details of document conversion."""

    model_config = {"extra": "forbid"}

    herramienta: HerramientaConversion
    version_herramienta: Optional[str] = None
    fecha_conversion: datetime  # ISO 8601 with timezone
    palabras_estimadas: Optional[int] = None


class GeneracionMetadata(BaseModel):
    """Traceability of LLM generation."""

    model_config = {"extra": "forbid"}

    proveedor: Optional[str] = None  # "ollama", "openrouter", "manual"
    modelo: Optional[str] = None
    fecha: Optional[datetime] = None
    prompt_id: Optional[str] = None
    prompt_version: Optional[str] = None
    parametros: Optional[Dict[str, Any]] = None  # e.g., {"temperature": 0.2}
    tokens_entrada: Optional[int] = None
    tokens_salida: Optional[int] = None
    coste_estimado_eur: Optional[float] = None
