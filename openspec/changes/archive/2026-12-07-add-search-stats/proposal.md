## Why

La CLI no permite consultar la base sin usar el servidor MCP: no hay forma de
buscar documentos ni de ver métricas del proyecto desde `oc`. Las consultas ya
existen como funciones puras en `core/query.py` (consumidas por el servidor
MCP), así que exponerlas como comandos delgados no añade lógica de negocio
nueva ni duplica reglas de búsqueda y conteo en la capa de interfaz.

## What Changes

- `core/query.py`: nueva función pura `estadisticas(base) -> Estadisticas`
  (dataclass frozen) que reutiliza `listar_documentos`, `leer_metadatos` y
  `leer_glosario`, sin Rich/Typer y sin tocar config ni LLM. Los autores se
  agrupan con `normalizar_autor`.
- `cli/main.py`: dos comandos nuevos como wrappers delgados que solo
  formatean la salida Rich: `oc search <consulta> [--campo] [--limite]` y
  `oc stats`.
- Tests nuevos: `tests/cli/test_search.py`, `tests/cli/test_stats.py`, más
  ampliación de `tests/core/test_query.py`.
- `docs/CLI_SPEC.md`: secciones `oc search` y `oc stats` con opciones, salida
  y exit codes (igual que en add-mcp-server).
- Sin cambios en `mcp_server/`, sin dependencias nuevas, sin cambios de
  comportamiento en comandos existentes.

## Capabilities

### New Capabilities
- (ninguna)

### Modified Capabilities
- `cli-layer`: comandos nuevos `oc search` y `oc stats`.
- `core-query`: función pura `estadisticas(base)` y sus tipos.

## Impact

- Modificados: `core/query.py`, `cli/main.py`, `tests/core/test_query.py`,
  `docs/CLI_SPEC.md`.
- Nuevos: `tests/cli/test_search.py`, `tests/cli/test_stats.py`.
- La tabla de exit codes existente queda intacta; el MCP no cambia.
