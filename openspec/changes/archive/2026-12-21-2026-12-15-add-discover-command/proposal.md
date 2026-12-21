# add-discover-command

## Why
Los curadores necesitan candidatos a perfiles (Autores, Obras, Conceptos)
antes de ingerir o perfilar. Hoy ese conocimiento vive solo en la memoria
del curador o se pierde al re-leer cada documento.

## What Changes
- cli-layer (ADDED): `oc discover <directorio> [--apply]` analiza los .md de
  un directorio con el LLM, detecta Autores/Pensadores, Obras y Conceptos
  Técnicos, y propone la creación de perfiles SIN crearlos nunca (modo
  copiloto). Dry-run por defecto (tabla + script); `--apply` inyecta la lista
  `entidades:` en el frontmatter de cada documento (unión ordenada, cuerpo
  byte a byte). Script propuesto: una línea por autor
  `oc generate profile --skip-existing "<nombre>"`.
- core-discovery (ADDED): capability nuevo con `core/discovery.py`: prompt
  con filtro de ruido, JSON estricto de tres listas, parseo/validación con
  ValueError, fusión idempotente e inyección en frontmatter.
- documento-schema (ADDED): `DocumentoMetadata` expone la lista `entidades`
  (necesario por `extra="forbid"`; sin el campo, un documento ya enriquecido
  sería rechazado).

## Capabilities

### New Capabilities
- None (los requisitos se añaden a capacidades existentes, salvo el nuevo
  core-discovery listado abajo).

### Modified Capabilities
- None.

### Added Capabilities
- `cli-layer`: requisito "the CLI MUST expose a discover command".
- `core-discovery`: capability nuevo, requisito "the core MUST discover
  entities from Markdown documents".
- `documento-schema`: requisito "DocumentoMetadata MUST expose an entidades
  list".

## Impact
- `schemas/documento.py`: campo `entidades: List[str] = Field(default_factory=list)`
- `core/discovery.py`: módulo nuevo (puro + función de inyección designada)
- `cli/main.py`: comando `discover` con tabla Rich y script propuesto
- `tests/core/test_discovery.py` y `tests/cli/test_discover_command.py`
- `docs/commands.md`: se regenera (`## oc discover` nuevo)
- Sin tocar `core/ingestion/converters.py`, `core/query.py`, `cli` de
  `generate profile` ni MCP (out of scope, como en triage)
- Sin conflicto con cambios archivados
