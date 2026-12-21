# OpenCurator (`oc`)

🌐 [English](README.md) | [Español](README.es.md)

> Transform raw documents into structured, verifiable, and sovereign knowledge.

OpenCurator is a CLI-first toolkit designed to ingest, enrich, and validate documents to build trustworthy, auditable, LLM-powered knowledge bases (LLM Wikis). It enforces strict traceability and separates AI generation from human curation, ensuring you remain in absolute control of your intellectual infrastructure.

## Core Philosophy

1. **Markdown is the Documental Truth**: Knowledge lives in portable, human-readable Markdown files with strict YAML frontmatter. No proprietary databases holding your content hostage.
2. **Git is the Historical Truth**: Version control tracks every change, ensuring full auditability and reversibility.
3. **SQLite is the Operational State**: A lightweight local database tracks jobs, execution logs, dependencies, and caching—*never* the document content itself.
4. **LLMs Propose, Code Validates**: AI models suggest metadata, tags, and relationships, but deterministic code (Pydantic) enforces the schema. Zero structural hallucinations are allowed into the curated state.
5. **Sovereignty by Design**: Models are swappable components (local Ollama or remote APIs), not the owners of your knowledge.

## Key Features

- **Epistemological Triage (`oc triage`)**: A gatekeeper that classifies and filters incoming documents *before* they enter your knowledge base, preventing junk from polluting your corpus.
- **Proactive Discovery (`oc discover`)**: Goes beyond passive search. Analyzes your existing corpus to identify missing authors, unlinked concepts, and potential relationships you didn't know you were looking for.
- **Strict Validation**: Pydantic v2 schema validation for all YAML frontmatter. If it doesn't match the contract, it doesn't get curated.
- **Traceability**: SHA-256 hashing of document bodies and raw text preservation to detect unauthorized changes and maintain provenance.
- **Agent-Ready (`opencurator-mcp`)**: Exposes your curated knowledge to AI agents via the Model Context Protocol (MCP), allowing them to query your library without owning or altering it.
- **CLI-First & Modular**: Designed for automation, scripting, and headless batch processing. The ecosystem is intentionally split to avoid monolithic bloat (Core, Utils, MCP).

## Tech Stack

- **Language**: Python 3.10+
- **CLI**: Typer + Rich
- **Validation**: Pydantic v2
- **Data**: SQLite (operational state), YAML (metadata), Markdown (content)
- **AI**: Ollama (local), OpenRouter / OpenAI (remote)
- **Ingestion**: `markitdown` (PDFs), `trafilatura` (URLs)

## Getting Started

### 1. Installation

Clone the repository and install dependencies in a virtual environment:

```bash
git clone https://github.com/opencurator/opencurator.git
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

### 4. Ingest and Triage Knowledge

Ingest a single PDF, a URL, or an entire directory. The system will place them in a staging area for review:

```bash
oc triage pdf path/to/document.pdf
# or triage a whole directory
oc triage dir path/to/documents/
```

### 5. Discover and Enrich

Once documents are in your library, let the system proactively find gaps and relationships:

```bash
oc discover
oc enrich-profiles
```

### 6. Validate Integrity

Audit all Markdown files to ensure they strictly comply with the Pydantic schema before final curation:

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

*(Note: The ecosystem is designed to be modular. `opencurator-utils` handles generic file operations, and `opencurator-mcp` handles agent communication, keeping the core lean and focused.)*

## License

MIT
