# add-unpack-command

## Why
Las fuentes llegan como ZIP y hay que extraerlas a mano antes del
pre-procesamiento. `oc unpack` automatiza esa tarea con un comando
determinista, sin LLM y sin fricción: descomprime todos los ZIP de un
directorio en el mismo sitio, conservando la estructura interna y sin pisar
nada existente.

## What Changes
- cli-layer (ADDED): nuevo comando `oc unpack [directorio]` (default `.`):
  busca `*.zip` de forma case-insensitiva en el directorio (no recursivo),
  los procesa en orden de nombre y extrae cada uno en el mismo directorio sin
  sobrescribir archivos existentes. Sin zips → amarillo
  `No se encontraron archivos ZIP` y exit 0; éxito → verde
  `✓ N archivos ZIP descomprimidos en <directorio>` y exit 0; directorio
  inexistente → rojo y exit 2. No usa LLM, no lee `config.yaml`, no requiere
  proyecto inicializado y no modifica documentos del proyecto.

## Capabilities

### New Capabilities
- None.

### Modified Capabilities
- `cli-layer`: un requisito ADDED para el comando `oc unpack`.

## Impact
- `cli/main.py`: comando `unpack` (stdlib `zipfile`, sin dependencias nuevas)
- Tests: `tests/cli/test_unpack.py` (nuevo)
- Sin cambios en `core/`, `schemas/` ni `mcp_server/`.
