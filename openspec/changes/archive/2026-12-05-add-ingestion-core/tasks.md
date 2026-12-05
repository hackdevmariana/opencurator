# Tasks: add-ingestion-core

## 1. Schema

- [x] 1.1 Añadir `resumen: Optional[str] = None` a `DocumentoMetadata` y sincronizar `docs/DATA_MODEL.md`
- [x] 1.2 Añadir los 3 tests de `resumen` a `tests/schemas/test_documento_schema.py`

## 2. Dependencias

- [x] 2.1 Declarar `markitdown[pdf]` en `requirements.txt` e instalar el backend PDF

## 3. Core de ingesta

- [x] 3.1 Crear `core/ingestion/llm_provider.py` con el protocolo `LLMProvider`
- [x] 3.2 Crear `core/ingestion/converters.py` (`convertir_pdf`, `convertir_url`)
- [x] 3.3 Crear `core/ingestion/metadata.py` (`extraer_metadatos`)
- [x] 3.4 Crear `core/ingestion/assembler.py` (`ensamblar_documento`, `guardar_crudo`)

## 4. Tests

- [x] 4.1 Crear fixture PDF y los tests de `tests/core/ingestion/`
- [x] 4.2 Ejecutar pytest y dejar la suite en verde

## 5. Cierre

- [x] 5.1 Validar el cambio con `openspec validate add-ingestion-core --strict`
- [x] 5.2 Confirmar `openspec status` con 4/4 artefactos completos
