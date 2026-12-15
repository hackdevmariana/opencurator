# add-triage-command

## Why
Antes de ingerir o normalizar, los curadores tienen directorios caóticos con
cientos de archivos descargados (libros, artículos, ensayos, panfletos).
Necesitan una forma rápida de separarlos en subcarpetas para revisión humana.

## What Changes
- cli-layer (ADDED): `oc triage <directorio> [--apply]` clasifica archivos
  PDF/MD/TXT con el LLM en `Libro`, `Articulo`, `Ensayo`, `Capitulo`,
  `Resumen`, `Resena`, `Anuncio`, `Legislacion`, `Otro`. Dry-run por defecto (tabla Rich con
  barra de progreso, nada se mueve); `--apply` mueve a
  `<directorio>/triage/<categoria>/`. `confianza: baja` marca la fila en
  amarillo (no enruta). Errores → `Desconocido` en `triage/errores/` sin
  abortar. Requiere `config.yaml` (exit 2 si falta). Otras extensiones se
  ignoran.
- core-classification (ADDED): capability nuevo con
  `core/classification/triage.py`: constantes de categorías, extracción de
  texto (PDF primeras 5 páginas vía pypdf, md/txt directo, truncado), prompt
  estricto JSON con definiciones/ejemplos por categoría y
  `clasificar_archivo(texto, llm) -> Clasificacion`.

## Capabilities

### New Capabilities
- None (los requisitos se añaden a capacidades existentes).

### Modified Capabilities
- None.

### Added Capabilities
- `cli-layer`: requisito "the CLI MUST expose a triage command".
- `core-classification`: capability nuevo, requisito "the core MUST classify
  triage files with an LLM prompt".

## Impact
- `core/classification/triage.py`: nuevo módulo (pypdf ya es dependencia)
- `cli/main.py`: comando `triage` con tabla Rich, barra de progreso y lógica
  de movimiento
- `tests/core/classification/test_triage.py` y `tests/cli/test_triage.py`
  (basenames únicos)
- `docs/commands.md`: se regenera (comando nuevo)
- Sin tocar `core/ingestion/converters.py`, `schemas/` ni otros módulos
- Sin conflicto con el change abierto `add-profile-packaging`
