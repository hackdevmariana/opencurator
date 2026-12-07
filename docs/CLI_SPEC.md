# CLI Specification

OpenCurator provides a command-line interface for ingesting, validating,
and managing knowledge bases. All commands follow the pattern:

    oc <command> [subcommand] [arguments] [options]

## Global Options

All commands accept:
- `--help`: Show help message and exit
- `--install-completion`: Install shell completion for current shell
- `--show-completion`: Show completion script for customization

## Commands

### oc setup

Detects the local LLM environment and generates a valid config.yaml.

```bash
oc setup
```

Behavior:
- Checks if Ollama is installed (via shutil.which)
- Lists available Ollama models
- Prompts user to select default provider (Ollama or API)
- Generates config.yaml with correct structure
- If config.yaml exists, asks for confirmation before overwriting

Exit codes:
- 0: Success
- 2: Error (Ollama not found, user cancelled, etc.)

### oc init [ruta]

Creates the project structure in the specified directory (default: current).

```bash
oc init
oc init /path/to/wiki
```

Creates:
- 00_inbox/ (documents pending review)
- 10_docs/ (verified documents)
- raw/ (original text with hashes)
- _meta/ (taxonomy, schemas)
- config.yaml (LLM configuration)

Exit codes:
- 0: Success
- 2: Error (config.yaml already exists, permission denied)

### oc ingest pdf <ruta>

Ingests one or more PDF files.

```bash
oc ingest pdf document.pdf
oc ingest pdf ./documents/
```

If ruta is a directory, processes all .pdf files in it.

Pipeline:
1. Convert PDF to Markdown (via markitdown)
2. Save raw text to raw/<hash>.md
3. Extract metadata via LLM (using Golden Window strategy)
4. Assemble DocumentoMetadata with Pydantic validation
5. Write 00_inbox/<id>.md
6. Display Rich summary table

Exit codes:
- 0: Success
- 2: Error (file not found, LLM error, validation error)

### oc ingest url <url>

Ingests content from a URL.

```bash
oc ingest url https://example.com/article
```

Pipeline:
1. Extract content via trafilatura
2. Save raw text to raw/<hash>.md
3. Extract metadata via LLM
4. Assemble and validate
5. Write 00_inbox/<id>.md

Exit codes:
- 0: Success
- 2: Error (download failed, extraction failed, validation error)

### oc validate

Validates all Markdown files in 00_inbox/ and 10_docs/.

```bash
oc validate
```

Behavior:
- Reads all *.md files in both directories
- Parses YAML frontmatter
- Validates against DocumentoMetadata schema
- Displays Rich table with status per file
- Shows totals (valid vs errors)

Exit codes:
- 0: All documents valid
- 1: At least one document has validation errors
- 2: Error (directories not found, permission denied)

### oc mcp [ruta]

Expone el proyecto como servidor MCP de solo lectura por stdio.

```bash
oc mcp
oc mcp /ruta/al/proyecto
```

Behavior:
- Requiere el extra opcional `mcp`: `pip install -e '.[mcp]'`
- El extra está acotado a `mcp>=1.2,<2` porque el código usa la API v1 (`mcp.server.fastmcp.FastMCP`), renombrada en mcp 2.x; con v2 el comando fallaría
- Si el extra no está instalado, imprime un error claro en stderr y sale con código 2
- No escribe nada en stdout: stdout es el canal del protocolo MCP
- Registra 6 herramientas de consulta: `list_documents`, `read_document`, `get_document_metadata`, `search_documents`, `get_glossary`, `get_profile`

Ejemplo de configuración de un cliente MCP:

```json
{
  "mcpServers": {
    "opencurator": {
      "command": "oc",
      "args": ["mcp", "/ruta/al/proyecto"]
    }
  }
}
```

Exit codes:
- 0: El servidor terminó normalmente
- 2: Error (extra `mcp` no instalado, ruta inexistente)

## Configuration File (config.yaml)

Structure:

```yaml
version: "1.0"
llm:
  default_provider: ollama
  providers:
    ollama:
      enabled: true
      model: qwen2.5:7b
      base_url: http://localhost:11434
    openrouter:
      enabled: false
      model: deepseek/deepseek-chat-v3
      api_key: ${OPENROUTER_API_KEY}
```

The CLI validates this file using Pydantic models. If the structure
is invalid, commands will fail with a clear error message.

## Error Handling

All commands follow these rules:
- Core exceptions (FileNotFoundError, ValidationError, ValueError) are
  caught and displayed as red messages without Python tracebacks
- Exit code 2 indicates execution errors
- Exit code 1 indicates validation errors (specific to validate command)
- Exit code 0 indicates success

Example error output:

```text
Error: La respuesta del LLM no es JSON valido: Expecting value: line 1 column 1
```

## Shell Completion

OpenCurator supports shell completion for bash, zsh, and fish.

Install completion:

```bash
oc --install-completion
```

Show completion script:

```bash
oc --show-completion
```
