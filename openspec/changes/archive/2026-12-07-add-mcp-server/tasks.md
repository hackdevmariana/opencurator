# Tasks: add-mcp-server

## 1. Artefactos

- [x] 1.1 Crear proposal.md, design.md, tasks.md y deltas (mcp-layer, cli-layer, core-query)
- [x] 1.2 Validar con `openspec validate add-mcp-server --strict` y esperar aprobación del usuario (aprobada con 3 ajustes aplicados)

## 2. Fase 1 — consultas puras (`core/query.py`)

- [x] 2.1 Tipos `ResumenDocumento` y `ResultadoBusqueda` + `rutas_documentos(base)`
- [x] 2.2 `listar_documentos(base, tipo=None)` (omite inválidos, orden por id)
- [x] 2.3 `leer_documento` y `leer_metadatos` (resolución por id o stem, FileNotFoundError)
- [x] 2.4 `buscar_documentos` (texto=título+cuerpo, insensible a tildes/mayúsculas, snippet)
- [x] 2.5 `leer_glosario` (parsear_glosario + título original) y `leer_perfil` (None si falta)
- [x] 2.6 Refactor `cli/main.py`: `_documentos_del_proyecto` wrapper + `validate` usa `rutas_documentos` (sin cambio de comportamiento)

## 3. Fase 2 — empaquetado y servidor

- [x] 3.1 `pyproject.toml`: extra `[mcp] = ["mcp>=1.2"]` y `mcp_server*` en packages.find
- [x] 3.2 `mcp_server/server.py`: `build_server(base)` (6 tools, docstrings ES, try/except → `"Error: ..."`) y `run(base)` stdio
- [x] 3.3 Comando `oc mcp [ruta]` (import diferido, error a stderr con `pip install -e '.[mcp]'`, exit 2, sin stdout)

## 4. Fase 3 — tests y docs (tras aprobación)

- [x] 4.1 `tests/core/test_query.py` (6 funciones, invalidos omitidos, búsqueda con tildes, perfil None)
- [x] 4.2 `tests/mcp_server/test_server.py` con `pytest.importorskip("mcp")`: registro de 6 tools + integración in-process (`create_connected_server_and_client_session`, `list_tools`, `call_tool` read_document)
- [x] 4.3 `docs/CLI_SPEC.md`: comando `oc mcp` y ejemplo `mcpServers`
- [x] 4.4 `pytest tests/ -q` en verde sin el extra instalado (tests mcp saltados) y refactor CLI sin regresiones