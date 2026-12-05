## Why

El núcleo de ingesta es el primer código de negocio: convierte fuentes externas
(PDF, URL) en documentos Markdown válidos bajo el contrato de DocumentoMetadata.
Sin spec, la capa de conversión puede divergir de las reglas "LLMs propose, code
validates". Además el pipeline necesita el campo `resumen` que el PRD preveía pero
el DATA_MODEL.md no incluía, y el extra de PDF de MarkItDown no estaba declarado.

## What Changes

- Añadir la capacidad `core-ingestion`: `LLMProvider`, `convertir_pdf`,
  `convertir_url`, `extraer_metadatos`, `ensamblar_documento` y `guardar_crudo`.
- Modificar la capacidad `documento-schema`: añadir `resumen: Optional[str] = None`.
- Actualizar `docs/DATA_MODEL.md`, `schemas/documento.py` y sus tests.
- Declarar `markitdown[pdf]` en `requirements.txt` (backend PDF ausente).

## Capabilities

### New Capabilities
- `core-ingestion`: conversión, extracción de metadatos LLM y ensamblado.

### Modified Capabilities
- `documento-schema`: nuevo campo opcional `resumen`.

## Impact

- Nuevo: `core/ingestion/`, `tests/core/ingestion/`, `tests/fixtures/minimal.pdf`.
- Modificados: `schemas/documento.py`, `docs/DATA_MODEL.md`, `requirements.txt`,
  `tests/schemas/test_documento_schema.py`.
- Importa: `schemas.documento`, `schemas.fuente`, `schemas.enums`.
- Fuera de alcance: CLI, scheduler, providers concretos (Ollama/OpenRouter),
  marker, cableado de `procesamiento`/`generacion`, validador de Wiki.
