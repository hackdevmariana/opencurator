# OpenCurator (`oc`)

> Transform raw documents into structured, verifiable knowledge.

OpenCurator is a CLI-first tool designed to ingest, enrich, and validate documents to build trustworthy, auditable, LLM-powered knowledge bases (LLM Wikis). It enforces strict traceability, separating human curation from AI generation.

## Core Philosophy

1. Markdown is the Documental Truth: The actual knowledge lives in portable Markdown files with strict YAML frontmatter.
2. Git is the Historical Truth: Version control tracks who changed what, when, and why.
3. SQLite is the Operational State: A lightweight database tracks jobs, execution logs, dependencies, and caching (never the document content itself).
4. LLMs Propose, Code Validates: AI models suggest metadata and summaries, but Pydantic and deterministic code enforce the schema and rules.

## Key Features (MVP)

- Ingestion: Convert PDFs (via `markitdown`) and URLs (via `trafilatura`) to clean Markdown. Supports single files or entire directories.
- Enrichment: Automatically extract tags, concepts, and relationships using local (Ollama) or remote (OpenRouter) LLMs with robust JSON enforcement.
- Validation: Strict Pydantic v2 schema validation for YAML frontmatter, ensuring zero structural hallucinations.
- Traceability: SHA-256 hashing of document bodies and raw text preservation to detect unauthorized changes.
- CLI-First: Designed for automation, scripting, and headless batch processing.

## Tech Stack

- Language: Python 3.10+
- CLI: Typer + Rich
- Validation: Pydantic v2
- Data: SQLite (operational state), YAML (metadata)
- AI: Ollama (local), OpenRouter (remote)

## Getting Started

### 1. Installation

Clone the repository and install dependencies in a virtual environment:

```bash
git clone https://github.com/your-username/opencurator.git
cd opencurator
python3 -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate
pip install -e .
```

### 2. Environment Setup

OpenCurator can automatically detect your local LLM environment (e.g., Ollama) and generate a valid configuration file:

```bash
oc setup
```

### 3. Initialize a Project

Create a new knowledge base directory with the required structure:

```bash
mkdir my-wiki && cd my-wiki
oc init
```

### 4. Ingest Knowledge

Ingest a single PDF, a URL, or an entire directory of documents:

```bash
oc ingest pdf path/to/document.pdf
# or ingest a whole directory
oc ingest pdf path/to/documents/
# or ingest a URL
oc ingest url https://example.com/article
```

### 5. Validate Integrity

Audit all Markdown files in `00_inbox/` and `10_docs/` to ensure they strictly comply with the Pydantic schema:

```bash
oc validate
```

## Project Structure

```text
opencurator/
├── core/           # Business logic (ingestion, validation, llm providers)
├── cli/            # Typer CLI commands and configuration parsing
├── schemas/        # Pydantic v2 models defining the data contract
├── tests/          # Unit and integration tests
├── docs/           # Architecture, PRD, and data model specifications
├── openspec/       # Spec-driven development records
├── pyproject.toml  # Project metadata and CLI entry points
└── README.md       # This file
```

## License

MIT
