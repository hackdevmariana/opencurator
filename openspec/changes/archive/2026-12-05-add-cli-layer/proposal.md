## Why

OpenCurator es CLI-first: sin comandos no hay forma de usar el núcleo de ingesta
ni de auditar los documentos generados. La capa CLI consolida `init`, `ingest` y
`validate` sobre las funciones ya probadas de `core.ingestion` y `schemas`, y
cierra huecos que se pospusieron expresamente en el cambio de ingesta (provider
de LLM concreto y cableado de `procesamiento`/`generacion`).

## What Changes

- Añadir la capacidad `cli-layer`: comandos `init`, `ingest pdf`, `ingest url` y
  `validate` con Typer + Rich, delgados sobre `core.ingestion` (solo E/S y salida
  por consola, sin lógica de negocio).
- Añadir la capacidad `llm-providers`: `OllamaProvider` mínimo sobre `httpx`
  (`POST {base_url}/api/generate`, `stream: false`) y `crear_llm(config)` para
  construir el provider desde `config.yaml`.
- Extender `ensamblar_documento` (`core-ingestion`, MODIFIED) con parámetros
  opcionales `procesamiento` y `generacion` (dicts validados por Pydantic) para
  dejar trazabilidad de la conversión y del modelo usados en `ingest`.
- Añadir `DocumentoMetadata.desde_markdown` (`documento-schema`, ADDED) para que
  `validate` no contenga lógica de parsing de frontmatter.
- Añadir `pyproject.toml` con el script de consola `oc = "cli.main:app"`.
- Manejo uniforme de errores: las excepciones del core
  (`FileNotFoundError`, `ValidationError`, `ValueError`, fallos del provider) se
  muestran como mensajes rojos sin traceback, con códigos de salida documentados.

## Capabilities

### New Capabilities
- `cli-layer`: contratos de los comandos de consola, manejo de errores y códigos
  de salida.
- `llm-providers`: contrato del `OllamaProvider` y de la factory `crear_llm`.

### Modified Capabilities
- `core-ingestion`: `ensamblar_documento` acepta `procesamiento` y `generacion`
  opcionales, validados y preservados en el documento ensamblado.
- `documento-schema`: nueva lectura `desde_markdown` (round-trip del frontmatter).

## Impact

- Nuevo: `cli/` (`main.py`, `config.py`, `llm.py`), `core/llm/` (`ollama.py`),
  `pyproject.toml`, `tests/cli/`, `tests/core/llm/`.
- Modificados: `schemas/documento.py` (+`desde_markdown`),
  `core/ingestion/assembler.py` (+parámetros opcionales), y sus tests.
- Depende de: `core.ingestion.*`, `schemas.*`, `typer`, `rich`, `pyyaml`, `httpx`.
- Fuera de alcance: providers OpenRouter, scheduler, API FastAPI, SQLite, marker.
