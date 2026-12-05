"""Document assembly and raw-text persistence for ingestion.

Spec: openspec/changes/add-ingestion-core/specs/core-ingestion/spec.md
"""

from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict

from schemas.documento import DocumentoMetadata
from schemas.enums import TipoDocumento


def ensamblar_documento(
    cuerpo: str,
    metadatos_propuestos: Dict[str, Any],
    fuente_original: Dict[str, Any],
    tipo_documento: TipoDocumento = "fuente",
) -> DocumentoMetadata:
    """Combine the converted body with proposed metadata and validate it.

    Technical fields (``id``, ``hash_cuerpo``, dates) are computed by code and
    any value proposed by the LLM for them is ignored.
    """
    ahora = datetime.now(timezone.utc)
    datos: Dict[str, Any] = {
        "tipo": tipo_documento,
        "fecha_creacion": ahora,
        "fecha_modificacion": ahora,
        "fuentes": [fuente_original],
        "hash_cuerpo": DocumentoMetadata.calcular_hash(cuerpo),
        "tags": metadatos_propuestos.get("tags", []),
        "conceptos": metadatos_propuestos.get("conceptos", []),
    }

    if "titulo" in metadatos_propuestos:
        datos["titulo"] = metadatos_propuestos["titulo"]
        datos["id"] = DocumentoMetadata.generar_id(metadatos_propuestos["titulo"])
    if "resumen" in metadatos_propuestos:
        datos["resumen"] = metadatos_propuestos["resumen"]

    return DocumentoMetadata(**datos)


def guardar_crudo(texto_crudo: str, directorio: str) -> str:
    """Persist raw text as ``<directorio>/<sha256-hex>.md`` and return its hash.

    The file is content-addressed: calling this twice with the same text does not
    overwrite the existing file and returns the same ``sha256:<hex>`` string.
    """
    hash_str = DocumentoMetadata.calcular_hash(texto_crudo)
    hexdigest = hash_str.split(":", 1)[1]
    destino = Path(directorio) / f"{hexdigest}.md"

    destino.parent.mkdir(parents=True, exist_ok=True)
    if destino.exists() and destino.read_text(encoding="utf-8") == texto_crudo:
        return hash_str
    destino.write_text(texto_crudo, encoding="utf-8")
    return hash_str
