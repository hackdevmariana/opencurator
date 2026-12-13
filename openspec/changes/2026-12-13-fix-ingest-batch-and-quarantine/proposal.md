# fix-ingest-batch-and-quarantine

## Why
`oc ingest pdf` solo acepta un argumento, un fallo de conversión/metadata no
deja rastro revisable del archivo problemático, y el ID del documento lo
decide el título que proponga el LLM, destruyendo la semántica del nombre
`Autor__Titulo.pdf` (convención que ya genera `rename-pdfs`).

## What Changes
- cli-layer (REMOVED+ADDED): el requisito de lote por directorio pasa a ser
  "múltiples rutas + cuarentena": `rutas` como lista, expansión de
  directorios, fallo por fallo sin abortar, aviso
  `⚠️ Falló <nombre>: <mensaje>`, movido a `raw/failed/<nombre>`, resumen
  `N archivos movidos a raw/failed/ para revisión manual.`, exit 1 si hubo
  fallos. El modo archivo único conserva su comportamiento actual.
- cli-layer (MODIFIED): el pipeline de `ingest pdf` deriva el ID del stem
  cuando contiene `__` (prioridad sobre el título del LLM).
- core-ingestion (ADDED): función pura `sugerir_id_desde_nombre(ruta) ->
  str | None`.

## Capabilities

### New Capabilities
- None.

### Modified Capabilities
- `cli-layer`: requisitos "ingest pdf MUST accept a directory for batch
  ingestion" (renombrado) e "ingest pdf MUST run the pipeline and save the
  document to the inbox".
- `core-ingestion`: nuevo requisito para `sugerir_id_desde_nombre`.

## Impact
- `cli/main.py`: `rutas: list[Path]`, expansión, bucle con cuarentena,
  integración del id sugerido en `_procesar_pdf`
- `core/ingestion/` (módulo nuevo `naming.py`): función pura
- `tests/cli/test_cli.py` y `tests/core/ingestion/test_naming.py`: tests
  nuevos
- NO se modifica `core/ingestion/converters.py` (actualizado manualmente)
