## Why

La ingesta extrae título, tags, resumen y conceptos, pero pierde el autor: un
dato bibliográfico esencial que el modelo puede identificar en el texto. El
esquema `FuenteItem` ya tiene `autor`, pero el modelo raíz `DocumentoMetadata` no,
así que el autor no puede curarse ni filtrarse a nivel de documento.

## What Changes

- Añadir `autor: Optional[List[str]] = None` al modelo raíz
  `DocumentoMetadata` (bloque Classification), manteniendo `extra="forbid"` y el
  round-trip por frontmatter (se omite del YAML cuando es `None`).
- Pedir explícitamente `autor` en el prompt de `extraer_metadatos` (clave en la
  lista y en el ejemplo few-shot). El campo es opcional: si el LLM no lo
  devuelve, el resultado es `None`; si devuelve un string, se coacciona a una
  lista de un elemento.
- `ensamblar_documento` pasa `autor` al documento y lo refleja en
  `fuentes[0].autor` cuando la fuente no trae ya un autor (sin sobreescribirlo).
- Actualizar `docs/DATA_MODEL.md` (modelo raíz y ejemplo de frontmatter).

## Capabilities

### New Capabilities
- Ninguna (amplía capacidades existentes).

### Modified Capabilities
- `documento-schema`: nuevo campo opcional `autor` en el modelo raíz.
- `core-ingestion`: la extracción semántica incluye `autor` (opcional) y el
  ensamblado lo propaga a la fuente original.

## Impact

- Modificados: `schemas/documento.py`, `core/ingestion/metadata.py`,
  `core/ingestion/assembler.py`, `docs/DATA_MODEL.md`.
- Tests: `tests/schemas/test_documento_schema.py`,
  `tests/core/ingestion/test_metadatos.py`,
  `tests/core/ingestion/test_ensamblar.py`.
- Sin nuevas dependencias ni migración: los documentos existentes (sin `autor`)
  siguen validando y su frontmatter no cambia.
