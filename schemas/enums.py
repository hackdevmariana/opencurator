"""Enumerated types shared across OpenCurator schemas.

All values are defined as ``Literal`` aliases following Pydantic v2 syntax.
"""

from typing import Literal

EstadoRevision = Literal[
    "borrador",
    "pendiente_revision",
    "verificado",
    "rechazado",
]

TipoDocumento = Literal[
    "fuente",
    "sintesis",
    "glosario",
    "faq",
    "indice",
    "procedimiento",
    "argumento",
    "mapa_conceptual",
    "perfil",
    "criterio",
]

TipoFuenteItem = Literal[
    "pdf",
    "url",
    "libro",
    "capitulo_libro",
    "articulo_academico",
    "transcripcion",
    "manual",
    "entrevista",
    "audio",
    "video",
    "documento_manual",
    "api",
]

HerramientaConversion = Literal[
    "markitdown",
    "marker",
    "trafilatura",
    "whisper",
    "manual",
]
