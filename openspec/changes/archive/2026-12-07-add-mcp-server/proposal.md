## Why

OpenCurator hoy solo se puede usar desde la CLI. Los agentes MCP necesitan leer
y buscar la base de conocimiento durante su ejecución, pero no deben depender de
parsear salida de terminal ni de acceder a los archivos por su cuenta: la capa
de exposición debe ser una interfaz delgada sobre consultas puras de `core/`.

## What Changes

- Nuevo módulo `core/query.py` con funciones puras (sin Rich/Typer) para listar,
  leer, buscar documentos, leer el glosario y leer un perfil.
- Refactor de `cli/main.py` para delegar en `core/query.py` la lógica de
  descubrimiento de documentos que hoy duplica (`_documentos_del_proyecto`,
  bucle inline de `validate`), sin cambiar el comportamiento de la CLI.
- Nuevo paquete `mcp_server/` (no `mcp/`, para no hacer shadowing del SDK) con
  `server.py` (`build_server(base)` y `run(base)`, transporte stdio) que registra
  6 herramientas mapeadas 1:1 a `core/query.py`.
- Nuevo comando `oc mcp [ruta]` que arranca el servidor. Dependencia como extra
  opcional `[mcp]` (`mcp>=1.2`); sin el extra, error claro a stderr y exit 2.
- Nada en stdout durante `oc mcp`: stdout es el canal del protocolo MCP.
- Las herramientas nunca lanzan excepciones al cliente: devuelven un string
  `"Error: ..."` para que el agente pueda reaccionar.

## Capabilities

### New Capabilities
- `core-query`: funciones puras de consulta sobre la base de un proyecto.
- `mcp-layer`: servidor MCP stdio y sus 6 herramientas de solo lectura.

### Modified Capabilities
- `cli-layer`: nuevo comando `oc mcp [ruta]` y refactor interno sin cambio de
  comportamiento.

## Impact

- Nuevos: `core/query.py`, `mcp_server/__init__.py`, `mcp_server/server.py`,
  `tests/core/test_query.py`, `tests/mcp_server/test_server.py`.
- Modificados: `cli/main.py`, `pyproject.toml` (extra `mcp` + paquete
  `mcp_server*` en discovery), `docs/CLI_SPEC.md`.
- Sin cambios de esquema ni de salida de comandos existentes. La suite debe
  pasar en verde sin el extra `mcp` instalado (los tests MCP se saltan).