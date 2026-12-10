## REMOVED Requirements

### Requirement: the MCP server MUST expose six thin query tools
**Reason**: el servidor pasa de seis a siete herramientas con la incorporación
de `list_criteria`; el requisito se reemplaza por su versión de siete
herramientas.
**Migration**: los tests que afirman seis herramientas se actualizan a siete
en este mismo change.

## ADDED Requirements

### Requirement: the MCP server MUST expose seven thin query tools
The `mcp_server` package (named `mcp_server/`, not `mcp/`) MUST provide
`build_server(base: Path) -> FastMCP` and `run(base) -> None` that start a
stdio MCP server exposing exactly these tools, each mapped 1:1 to a core
function: `list_documents(tipo)` → `listar_documentos`, `read_document(id)` →
`leer_documento`, `get_document_metadata(id)` → `leer_metadatos`,
`search_documents(consulta, campo="texto")` → `buscar_documentos`,
`get_glossary(termino)` → `leer_glosario` (filtered by slug when `termino` is
given), `get_profile(entidad)` → `leer_perfil` and `list_criteria(nivel)` →
`listar_criterios` (from `core.generation.criterion`, filtered by exact `nivel`
when given, returning one line per criterion with its id, titulo, nivel, ambito
and ruta_relativa). Each tool MUST be a thin wrapper (argument parsing plus a
single core call) with a Spanish description stating what it returns and which
arguments it accepts. A tool MUST NOT raise an exception to the client: on any
error it MUST return a string starting with `Error: `. The server MUST NOT
contain business logic and MUST NOT depend on Rich or Typer.

#### Scenario: the server registers the seven tools
- **WHEN** `build_server(base)` is built for a valid project
- **THEN** the registered tool names are exactly `list_documents`, `read_document`, `get_document_metadata`, `search_documents`, `get_glossary`, `get_profile`, `list_criteria`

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

#### Scenario: list_criteria returns the curator's criteria
- **WHEN** the project holds two criteria and `list_criteria` is called
- **THEN** one line per criterion is returned with its id, titulo, nivel, ambito and ruta_relativa

#### Scenario: list_criteria filters by level
- **WHEN** `list_criteria` is called with `nivel: "preferencia"` while another level exists
- **THEN** only the `preferencia` criteria are returned, or `(sin criterios)` when none match
