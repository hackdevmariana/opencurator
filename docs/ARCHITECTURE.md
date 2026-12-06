# Architecture

OpenCurator follows a strict layered architecture where each layer has a single,
well-defined responsibility. The core principle is separation of concerns:
the CLI is thin, the core is pure, and the schemas are the contract.

## Layers

```text
+--------------------------------------------------+
|                   CLI (cli/)                     |
|  Typer commands, Rich output, file I/O           |
|  NO business logic here                          |
+--------------------------------------------------+
            |
            v
+--------------------------------------------------+
|                  Core (core/)                    |
|  Pure Python functions: ingestion, metadata,     |
|  assembly, cleaning, LLM providers               |
|  Testable without filesystem or network          |
+--------------------------------------------------+
            |
            v
+--------------------------------------------------+
|                Schemas (schemas/)                |
|  Pydantic v2 models: the data contract           |
|  Extra fields forbidden, strict validation       |
+--------------------------------------------------+
            |
            v
+--------------------------------------------------+
|              Storage (filesystem)                |
|  Markdown + YAML frontmatter (documental truth)  |
|  SQLite (operational state: jobs, logs)          |
|  Git (historical truth: who changed what)        |
+--------------------------------------------------+
```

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
- `main.py`: Typer app with commands (init, ingest, validate, setup)
- `config.py`: Loads and validates config.yaml with Pydantic
- `llm.py`: Factory for LLM providers (Ollama, OpenRouter)

### core/
- `ingestion/converters.py`: PDF and URL to Markdown conversion
- `ingestion/metadata.py`: LLM-based metadata extraction
- `ingestion/assembler.py`: Combines body + metadata into DocumentoMetadata
- `llm/ollama.py`: Ollama API client with JSON enforcement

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
- Schema tests for every validation rule
- Fake LLM provider for deterministic metadata extraction tests
- 167+ passing tests as of MVP completion

## Future Extensions

- FastAPI layer exposing the same core functions
- Scheduler for nightly batch processing
- Generation commands (glossary, profiles, FAQs)
- Relationship graph between documents
