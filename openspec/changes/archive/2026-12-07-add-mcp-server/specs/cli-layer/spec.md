## ADDED Requirements

### Requirement: the CLI MUST expose an mcp command
`oc mcp [ruta]` MUST start the MCP server over stdio for the project at
`ruta` (default: the current working directory). When the optional `mcp`
dependency is not installed the command MUST print a clear error to stderr
that includes `pip install -e '.[mcp]'` and MUST exit with code 2 before
starting the server. When `ruta` does not exist or is not a directory the
command MUST fail with exit code 2. While serving, the command MUST write
nothing to stdout because stdout is the MCP protocol channel.

#### Scenario: missing mcp extra fails clearly
- **WHEN** `oc mcp` runs in an environment without the `mcp` extra
- **THEN** an error mentioning `pip install -e '.[mcp]'` is written to stderr and the exit code is 2

#### Scenario: a missing path fails with exit 2
- **WHEN** `oc mcp /ruta/inexistente` runs
- **THEN** the exit code is 2

#### Scenario: a valid project starts the stdio server without stdout noise
- **WHEN** `oc mcp` runs for a valid project with the `mcp` extra installed
- **THEN** the server runs over stdio and no non-protocol output is written to stdout