# Roadmap

This document outlines the evolution of OpenCurator: what is already
implemented, what comes next, and the long-term vision.

## Completed (MVP)

- [x] Core ingestion pipeline (PDF and URL)
- [x] Pydantic v2 schema validation
- [x] CLI with init, ingest, validate, setup commands
- [x] Local LLM integration (Ollama)
- [x] Batch processing (directory input)
- [x] Golden Window context strategy
- [x] Slug normalization for tags and concepts
- [x] Hash-based integrity checking
- [x] Rich terminal output with progress tables
- [x] 354 passing tests

## Completed (Post-MVP)

- [x] `oc generate glossary` — unified glossary in `_meta/glosario.md`, with
  `--retry-failed` to regenerate only placeholder definitions
- [x] `oc generate profile <entity>` — entity profiles from document mentions,
  including work de-duplication and a `--quick` single-call mode
- [x] `oc deduplicate` — removes documents that share the same `hash_cuerpo`
- [x] `oc rename` — filename normalisation with collision-safe numeric suffixes
- [x] `oc checknames` — interactive review of file names, kept in sync with the
  frontmatter `id`
- [x] `oc normalize` — cleanup of artificial line breaks, hyphenated splits and
  page numbering
- [x] MCP server (`oc mcp`) — read-only stdio server exposing six query tools
  over [core query](../openspec/specs/core-query/spec.md)

## Pending

### FastAPI Layer

Expose core functions via REST API:

- POST /ingest/pdf: Upload and ingest a PDF
- POST /ingest/url: Ingest content from URL
- GET /documents: List all documents with filters
- GET /documents/{id}: Get document by ID
- POST /validate: Validate a document
- GET /graph: Get relationship graph

Implementation:
- Wrap core functions in FastAPI endpoints
- Add authentication (API keys)
- Add rate limiting
- Generate OpenAPI documentation

### oc generate faq

Generate frequently asked questions from the knowledge base.

Output: _meta/faq.md with questions, answers, and source references.

Implementation:
- Analyze document themes and concepts
- Generate plausible questions a reader might ask
- Extract answers from documents with citations

### oc generate relations

Detect relationships between documents.

Output: Update relaciones field in each document's YAML.

Implementation:
- Extract key concepts from each document
- Compute similarity between documents
- Suggest typed relationships (relacionado_con, cita, contradice, etc.)
- Mark as "sugerida" (pending human review)

### oc review

Interactive review interface for pending documents.

Features:
- Show document with metadata
- Allow editing title, tags, summary
- Approve or reject document
- Move from 00_inbox/ to 10_docs/

Implementation:
- Text-based UI with curses or textual
- Or web interface with Streamlit

### oc sync <obsidian-vault>

Sync documents to an Obsidian vault.

Features:
- Copy 10_docs/ to Obsidian vault
- Generate Obsidian-style links ([[document]])
- Update Dataview queries

Implementation:
- Watch 10_docs/ for changes
- Copy to vault with link transformation
- Generate _meta/dataview-queries.md

## Long-term Vision

### oc graph

Visualize the document relationship graph.

Output: Interactive HTML graph or DOT file for Graphviz.

Implementation:
- Read relaciones from all documents
- Build adjacency list
- Render with networkx or pyvis

### Scheduler

Run batch jobs on a schedule (e.g., nightly).

Jobs:
- Ingest new files from a watched directory
- Generate glossary, profiles, FAQs
- Detect relationships between documents
- Check for expired documents (vigencia.estado = "obsoleto")

Implementation:
- Use APScheduler or cron
- Store job history persistently
- Send notifications on completion/error

### Multi-language Support

Support documents in languages other than Spanish.

Features:
- Detect document language
- Generate metadata in same language
- Support multilingual knowledge bases

Implementation:
- Add language detection (langdetect or fasttext)
- Adjust prompts for language-specific extraction
- Add language field to schema

### Plugin System

Allow third-party plugins to extend OpenCurator.

Examples:
- Custom converters (e.g., DOCX, EPUB)
- Custom LLM providers (e.g., Anthropic, Google)
- Custom output formats (e.g., HTML, PDF)

Implementation:
- Define plugin interface
- Load plugins from ~/.opencurator/plugins/
- Register via entry points

### Distributed Processing

Process large batches across multiple machines.

Features:
- Split document list across workers
- Aggregate results
- Handle failures gracefully

Implementation:
- Use Celery or Ray
- Add distributed task queue
- Monitor with web dashboard

### Knowledge Base Marketplace

Share and discover knowledge bases.

Features:
- Publish knowledge base to registry
- Import knowledge base from registry
- Version control for knowledge bases

Implementation:
- Central registry (like PyPI)
- CLI commands: oc publish, oc import
- Authentication and access control
