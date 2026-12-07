# mcp-layer Specification

## Purpose
TBD - created by archiving change add-mcp-server. Update Purpose after archive.
## Requirements
### Requirement: the MCP server MUST expose six thin query tools
The `mcp_server` package (named `mcp_server/`, not `mcp/`) MUST provide
`build_server(base: Path) -> FastMCP` and `run(base) -> None` that start a
stdio MCP server exposing exactly these tools, each mapped 1:1 to a
`core.query` function: `list_documents(tipo)` → `listar_documentos`,
`read_document(id)` → `leer_documento`, `get_document_metadata(id)` →
`leer_metadatos`, `search_documents(consulta, campo="texto")` →
`buscar_documentos`, `get_glossary(termino)` → `leer_glosario` (filtered by
slug when `termino` is given) and `get_profile(entidad)` → `leer_perfil`. Each
tool MUST be a thin wrapper (argument parsing plus a single core call) with a
Spanish description stating what it returns and which arguments it accepts.
A tool MUST NOT raise an exception to the client: on any error it MUST return
a string starting with `Error: `. The server MUST NOT contain business logic
and MUST NOT depend on Rich or Typer.

#### Scenario: the server registers the six tools
- **WHEN** `build_server(base)` is built for a valid project
- **THEN** the registered tool names are exactly `list_documents`, `read_document`, `get_document_metadata`, `search_documents`, `get_glossary`, `get_profile`

#### Scenario: read_document returns metadata and body
- **WHEN** the `read_document` tool is called with an existing document id
- **THEN** it returns the document metadata and full body

#### Scenario: a missing document is returned as an error string
- **WHEN** `read_document` is called with an unknown id
- **THEN** it returns a string starting with `Error: ` and does not raise

#### Scenario: get_glossary filters by term
- **WHEN** `get_glossary` is called with a `termino`
- **THEN** it returns only the matching glossary entry or an `Error: ` string when absent

#### Scenario: get_profile reports a missing profile
- **WHEN** `get_profile` is called for an entity with no profile
- **THEN** it returns a string starting with `Error: `

#### Scenario: search_documents with invalid campo returns an error string
- **WHEN** `search_documents` is called with `campo="titulo"`
- **THEN** it returns a string starting with `Error: ` and does not raise

