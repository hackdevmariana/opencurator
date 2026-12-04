## Why

El modelo raíz DocumentoMetadata es el contrato que compone todos los sub-modelos ya
probados (fuente, relación, revisión/vigencia, procesamiento/generación). Sin una spec
formal, la composición puede divergir de `docs/DATA_MODEL.md` y de las specs archivadas.

## What Changes

- Añadir la capacidad `documento-schema` que define el contrato Pydantic v2 de
  `DocumentoMetadata`: identidad, fechas, fuentes, `basado_en`, clasificación, gobierno,
  integridad y métodos de serialización.
- Implementar `schemas/documento.py` componiendo los sub-modelos existentes.
- Añadir `tests/schemas/test_documento_schema.py` con los escenarios críticos.

## Capabilities

### New Capabilities
- `documento-schema`: contrato del modelo raíz `DocumentoMetadata`.

### Modified Capabilities

## Impact

- Código nuevo: `schemas/documento.py`, `tests/schemas/test_documento_schema.py`.
- Importa: `schemas.enums`, `schemas.fuente`, `schemas.relacion`, `schemas.revision`,
  `schemas.procesamiento`.
- Fuera de alcance: `schemas/argumento.py`, `schemas/perfil.py`, CLI, validador de Wiki.
