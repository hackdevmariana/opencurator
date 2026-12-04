"""Schema for external bibliographic or documentary sources."""

import re
from datetime import date
from typing import List, Optional

from pydantic import BaseModel, field_validator, model_validator

from .enums import TipoFuenteItem

_FECHA_FLEXIBLE_PATTERN = r"^\d{4}(?:-(?:0[1-9]|1[0-2])(?:-(?:0[1-9]|[12]\d|3[01]))?)?$"
_HASH_PATTERN = r"^sha256:[a-f0-9]{64}$"
_SLUG_PATTERN = r"^[a-z0-9]+(-[a-z0-9]+)*$"


class FuenteItem(BaseModel):
    """A single external source. Each instance is validated according to its type."""

    model_config = {"extra": "forbid"}

    id: str  # e.g., "fuente-vitoria-001"
    tipo: TipoFuenteItem

    # Common fields
    titulo: Optional[str] = None
    autor: Optional[List[str]] = None
    fecha_publicacion_original: Optional[str] = None  # Flexible: YYYY, YYYY-MM, YYYY-MM-DD
    fecha_publicacion_edicion: Optional[str] = None
    licencia: Optional[str] = None

    # Type-specific fields
    archivo_original: Optional[str] = None  # Required for pdf, audio, video
    hash_original: Optional[str] = None
    url: Optional[str] = None  # Required for url
    fecha_consulta: Optional[date] = None
    editorial: Optional[str] = None
    ciudad: Optional[str] = None
    edicion: Optional[str] = None
    traductor: Optional[str] = None
    isbn: Optional[str] = None
    paginas_citadas: Optional[str] = None
    duracion: Optional[str] = None  # For audio/video

    @field_validator("id")
    @classmethod
    def validar_id(cls, v: str) -> str:
        if not re.match(_SLUG_PATTERN, v):
            raise ValueError(
                "ID must be a valid slug (lowercase, numbers, hyphens)"
            )
        return v

    @field_validator("hash_original")
    @classmethod
    def validar_hash_original(cls, v: Optional[str]) -> Optional[str]:
        if v is not None and not re.match(_HASH_PATTERN, v):
            raise ValueError(
                f"Invalid hash format: '{v}'. Must be 'sha256:<64 hex chars>'"
            )
        return v

    @field_validator(
        "fecha_publicacion_original", "fecha_publicacion_edicion", mode="before"
    )
    @classmethod
    def validar_fecha_flexible(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        s = str(v)
        # Strict format: YYYY, YYYY-MM (month 01-12) or YYYY-MM-DD (day 01-31)
        if not re.match(_FECHA_FLEXIBLE_PATTERN, s):
            raise ValueError(
                f"Invalid date format: '{s}'. Use YYYY, YYYY-MM, or YYYY-MM-DD"
            )
        # Reject impossible calendar dates (e.g., 2026-02-31)
        if len(s) == 10:
            try:
                date(int(s[:4]), int(s[5:7]), int(s[8:10]))
            except ValueError:
                raise ValueError(f"Invalid calendar date: '{s}'") from None
        return s

    @model_validator(mode="after")
    def validar_por_tipo(self):
        # PDF/audio/video require archivo_original
        if self.tipo in ("pdf", "audio", "video") and not self.archivo_original:
            raise ValueError(
                f"Fuente '{self.id}' ({self.tipo}) requiere 'archivo_original'"
            )
        # URL requires url
        if self.tipo == "url" and not self.url:
            raise ValueError(f"Fuente '{self.id}' (url) requiere 'url'")
        # Books/chapters/articles require titulo and autor
        if self.tipo in ("libro", "capitulo_libro", "articulo_academico"):
            if not self.titulo or not self.autor:
                raise ValueError(
                    f"Fuente '{self.id}' ({self.tipo}) requiere 'titulo' y 'autor'"
                )
        return self
