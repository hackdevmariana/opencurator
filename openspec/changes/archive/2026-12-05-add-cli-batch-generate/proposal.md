## Why

Ingerir fuentes de una en una obliga a repetir el comando para cada PDF o URL, y
la CLI todavía no expone un punto de entrada para los artefactos derivados
(glosario y perfiles de entidad) que el flujo de curación necesita. Además, la
salida real del comando arrastra el `DependencyWarning` de urllib3 sobre SOCKS,
que no aporta nada al usuario final.

## What Changes

- `ingest pdf` acepta un archivo o un directorio: con un directorio itera
  `*.pdf`, muestra el progreso por archivo y cierra con una tabla
  (Archivo/ID/Título/Estado). Un directorio sin PDFs es un error de ejecución;
  un fallo por archivo no aborta el lote y se refleja como fila de error.
- `ingest url` acepta una URL o un archivo `.txt` con una URL por línea
  (ignorando vacías y `#comentarios`), ingiriendo el lote con la misma tabla.
- Nuevo subcomando `generate` con stubs accionables: `generate glossary`
  (prepara `_meta/glosario.md` a partir de `00_inbox/` y `10_docs/`) y
  `generate profile <nombre_entidad>` (prepara `_meta/perfiles/<slug>.md`). La
  lógica pesada vivirá en `core.generation` en un cambio futuro; los stubs solo
  validan el proyecto y describen el resultado esperado.
- La salida de la CLI no debe contener warnings de dependencias de terceros
  (p. ej. `SOCKS`/`DependencyWarning` de urllib3).
- Exit codes: se añade que la ingesta por lote sale con 1 cuando algún elemento
  falla (mismo espíritu que `validate`), manteniendo 2 para errores de ejecución.

## Capabilities

### New Capabilities
- Ninguna (amplía `cli-layer`).

### Modified Capabilities
- `cli-layer`: modos de lote en `ingest`, subcomando `generate`, salida limpia
  sin warnings de terceros y exit code 1 para fallos parciales de lote.

## Impact

- Modificados: `cli/main.py` (refactor de `_procesar_pdf`, lote en
  `ingest pdf`/`ingest url`, sub-app `generate`).
- Tests: `tests/cli/test_cli.py` (lote PDF, lote URL, stubs de `generate`,
  ausencia del warning de urllib3).
- Sin nuevas dependencias ni cambios en `core/` (los stubs de `generate` no
  implementan generación real).
