# OpenCurator (`oc`)

> Transform raw documents into structured, verifiable knowledge.

OpenCurator is a CLI-first tool designed to ingest, enrich, and validate documents to build trustworthy, auditable, LLM-powered knowledge bases (LLM Wikis). It enforces strict traceability, separating human curation from AI generation.

## Core Philosophy

1. **Markdown is the Documental Truth:** The actual knowledge lives in portable Markdown files with strict YAML frontmatter.
2. **Git is the Historical Truth:** Version control tracks who changed what, when, and why.
3. **SQLite is the Operational State:** A lightweight database tracks jobs, execution logs, dependencies, and caching (never the document content itself).
4. **LLMs Propose, Code Validates:** AI models suggest metadata and summaries, but Pydantic and deterministic code enforce the schema and rules.

## Key Features (MVP)

- **Ingestion:** Convert PDFs (`marker`/`markitdown`) and URLs (`trafilatura`) to clean Markdown.
- **Enrichment:** Automatically extract tags, concepts, and relationships using local (Ollama) or remote (OpenRouter) LLMs.
- **Validation:** Strict Pydantic v2 schema validation for YAML frontmatter.
- **Traceability:** SHA-256 hashing of document bodies and approval states to detect unauthorized changes.
- **CLI-First:** Designed for automation, scripting, and headless batch processing (e.g., via cron).

## Tech Stack

- **Language:** Python 3.10+
- **CLI:** Typer + Rich
- **Validation:** Pydantic v2
- **Data:** SQLite (operational state), YAML (metadata)
- **AI:** Ollama (local), OpenRouter (remote)

## Getting Started

*(Instructions will be added as the MVP is built)*

## Project Structure

```text
opencurator/
├── core/           # Business logic (ingestion, validation, generation)
├── cli/            # Typer CLI commands
├── api/            # FastAPI endpoints (Phase 2)
├── scheduler/      # Cron/batch job runners
├── schemas/        # Pydantic models
├── tests/          # Unit and integration tests
└── docs/           # Architecture and PRD documentation
```

## License

MIT
