# add-rename-pdfs

## Why
Los PDFs de la hackathón llegan con nombres arbitrarios (descargas,
números, autores incompletos) y renombrarlos a mano uno a uno no escala.
`oc rename-pdfs` usa el LLM local (Ollama) para proponer
`Autor__Titulo.pdf` a partir de las primeras páginas de cada PDF, con
dry-run por defecto para revisar la tabla antes de tocar nada.

## What Changes
- cli-layer (ADDED): `oc rename-pdfs [directorio] [--apply] [--model <modelo>]`:
  busca `*.pdf` (case-insensitive, no recursivo, orden por nombre), extrae
  autor/título con el LLM y muestra una tabla Rich con columnas `Original`,
  `Propuesto`, `Estado`. Por defecto dry-run; solo renombra con `--apply`.
  JSON inválido o campos vacíos → `⚠️ Revisar manualmente` sin renombrar;
  PDF sin texto (escaneado) → aviso y salto; destino ya existente → aviso
  rojo sin sobrescribir. Exit 0 en éxito/dry-run, exit 2 si el directorio no
  existe, falta `config.yaml` o el LLM falla.
- core-extraction (NEW): paquete `core.extraction` con la función pura
  `extraer_metadatos_pdf(ruta, llm)` (lee las primeras 3 páginas, pide JSON
  estricto `{"autor", "titulo"}`, devuelve `ExtraccionPdf` o lanza
  `ErrorExtraccion(ValueError)`) y `construir_nombre_pdf(autor, titulo)`
  (quita tildes, espacios→`_`, separador `__`).

Distinción con `oc rename`: ese normaliza nombres (espacios, caracteres
peligrosos) sin tocar el contenido; `rename-pdfs` decide el nombre desde el
contenido semántico vía LLM.

## Capabilities

### New Capabilities
- `core-extraction`: extracción de metadatos de PDF con LLM y construcción
  del nombre propuesto (lógica pura, nunca escribe ni renombra).

### Modified Capabilities
- `cli-layer`: un requisito ADDED para `oc rename-pdfs`.

## Impact
- `core/extraction/` (paquete nuevo: `__init__.py`, `pdf_metadata.py`)
- `cli/main.py`: comando `rename-pdfs`
- `requirements.txt` y `pyproject.toml`: nueva dependencia `pypdf`
  (justificada en design)
- Tests: `tests/core/extraction/test_pdf_metadata.py` y
  `tests/cli/test_rename_pdfs.py` (LLM mockeado)
- `docs/commands.md` regenerado con `scripts/generate_docs.py`
- Sin cambios en `core/query.py`, `schemas/` ni `mcp_server/`.
