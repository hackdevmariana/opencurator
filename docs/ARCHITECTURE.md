# Architecture

OpenCurator follows a strict layered architecture where each layer has a single,
well-defined responsibility. The core principle is separation of concerns:
the interfaces are thin, the core is pure, and the schemas are the contract.

## Layers

```text
+---------------------+   +----------------------+   +---------------------+
|     CLI (cli/)      |   | MCP (mcp_server/)    |   |   API (future)      |
| Typer, Rich, file   |   | FastMCP over stdio   |   | FastAPI             |
| I/O                 |   |                      |   |                     |
| NO business logic   |   | NO business logic    |   | NO business logic   |
+----------+----------+   +----------+-----------+   +----------+----------+
           \                         |                          /
            \                        |                         /
             +-----------------------+------------------------+
                                     |
                                     v
+--------------------------------------------------------------+
|                       Core (core/)                           |
|  Pure Python functions: ingestion, metadata, assembly,       |
|  cleaning, generation, queries, LLM providers                |
|  Testable without filesystem or network                      |
+--------------------------------------------------------------+
             |
             v
+--------------------------------------------------------------+
|                  Schemas (schemas/)                          |
|  Pydantic v2 models: the data contract                       |
|  Extra fields forbidden, strict validation                   |
+--------------------------------------------------------------+
             |
             v
+--------------------------------------------------------------+
|              Storage (filesystem)                            |
|  Markdown + YAML frontmatter: 00_inbox/ and 10_docs/         |
|  raw/: audited source text, keyed by SHA-256                 |
|  _meta/: glossary and profiles                               |
|  Git: version history of the knowledge base                  |
+--------------------------------------------------------------+
```

## The Interface Rule

Interfaces contain no business logic. Every CLI command, MCP tool or API
endpoint is a thin adapter: it parses its inputs, calls the corresponding
`core/` function and renders the result. A command, tool or endpoint maps
1:1 to a core capability — behaviour changes in `core/`, and the interfaces
only expose it.

The normative behaviour of each interface lives in the OpenSpec records:

- CLI: [openspec/specs/cli-layer/spec.md](../openspec/specs/cli-layer/spec.md)
- MCP: [openspec/specs/mcp-layer/spec.md](../openspec/specs/mcp-layer/spec.md)
- Read-only query functions shared by both:
  [openspec/specs/core-query/spec.md](../openspec/specs/core-query/spec.md)

## Key Design Decisions

### 1. Markdown is the Documental Truth
All knowledge lives in portable Markdown files with YAML frontmatter.
This means:
- Files can be opened with any text editor
- Obsidian, Logseq, or any PKM tool can read them
- No vendor lock-in
- Git tracks changes naturally

### 2. LLMs Propose, Code Validates
The LLM is treated as an unreliable narrator. It suggests metadata
(title, tags, summary, concepts), but Pydantic enforces the structure.
If the LLM returns malformed JSON or invalid fields, the document
is rejected, not silently corrupted.

### 3. Golden Window Context Strategy
For large documents (books of 400+ pages), we do not send the entire
text to the LLM for metadata extraction. Instead:
- First 4000 characters: used for title and author (always at the start)
- First 15000 characters: used for summary and concepts
This prevents the LLM from being distracted by back-matter
(publisher catalogs, "in the same collection" lists, etc.)

### 4. Hash-Based Integrity
Every document has two hashes:
- `hash_cuerpo`: SHA-256 of the Markdown body (without frontmatter)
- `hash_original`: SHA-256 of the source file (PDF, etc.)
If the body changes after approval, the hash no longer matches,
and the document is flagged for re-review.

## Module Responsibilities

### cli/
- `main.py`: Typer app with the commands `setup`, `init`,
  `ingest pdf/url`, `validate`, `generate glossary/profile`, `normalize`,
  `checknames`, `deduplicate`, `rename` and `mcp`
- `config.py`: Loads and validates config.yaml with Pydantic
- `llm.py`: Factory for LLM providers (Ollama, OpenRouter, OpenAI)
- `rename.py`: Pure filename normalisation helpers used by `oc rename`

### core/
- `ingestion/converters.py`: PDF and URL to Markdown conversion
- `ingestion/metadata.py`: LLM-based metadata extraction
- `ingestion/assembler.py`: Combines body + metadata into DocumentoMetadata
- `ingestion/llm_provider.py`: Minimal `LLMProvider` protocol
- `llm/ollama.py`: Ollama API client with JSON enforcement
- `cleaning.py`: Body cleanup for `oc normalize` (artificial line breaks,
  hyphenated splits, page numbering) and `hash_cuerpo` recalculation
- `generation/glossary.py`: Concept grouping, definition generation and
  glossary rendering
- `generation/profile.py`: Mention search, work de-duplication, section
  generation and profile rendering
- `query.py`: Pure read-only queries over a project (list, read, search,
  glossary, profile); no Rich or Typer dependency
- `names.py`: Shared author-name normalisation (case, accents, middle
  initials and particles such as "von" or "de")

### mcp_server/
- `server.py`: `build_server(base)` builds a FastMCP server with six
  read-only tools; `run(base)` serves it over stdio. Every tool is a thin
  wrapper over `core.query` and returns errors as strings starting with
  `Error: ` instead of raising.

### schemas/
- `documento.py`: Root model DocumentoMetadata
- `fuente.py`: FuenteItem (external bibliographic sources)
- `relacion.py`: RelacionMetadata (typed relationships)
- `revision.py`: RevisionMetadata and VigenciaMetadata
- `procesamiento.py`: ProcesamientoMetadata and GeneracionMetadata
- `enums.py`: Literal types for states and categories

## Data Flow

```text
User runs: oc ingest pdf document.pdf
    |
    v
[CLI] Reads file, calls core functions
    |
    v
[Core] convertir_pdf() -> (markdown_body, raw_text)
    |
    v
[Core] guardar_crudo(raw_text, "raw/") -> hash
    |
    v
[Core] extraer_metadatos(raw_text[:15000], "pdf", llm)
    |
    v
[LLM] Returns JSON: {titulo, autor, tags, resumen, conceptos}
    |
    v
[Core] ensamblar_documento(body, metadata, source_info)
    |
    v
[Schemas] Pydantic validates -> DocumentoMetadata instance
    |
    v
[CLI] Writes 00_inbox/<id>.md with frontmatter + body
    |
    v
[CLI] Shows Rich summary table
```

## Testing Strategy

- Unit tests for every core function (no filesystem, no network)
- Integration tests for CLI commands using CliRunner
- Integration tests for the MCP tools against an in-memory client session
- Schema tests for every validation rule
- Fake LLM provider for deterministic metadata extraction tests
- 354 passing tests as of the current revision

## Future Extensions

- FastAPI layer exposing the same core functions
- Scheduler for nightly batch processing
- FAQ generation
- Relationship graph between documents
