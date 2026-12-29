# Proposal: add-queue-command

## Why

The curator captures intentions in low-friction contexts (reading a physical
book, a mobile note) but has no first-class place to park them and no path that
turns them into reviewable drafts. Today `oc generate profile` requires corpus
mentions and creates a final profile directly; there is no backlog, no
ambiguity workflow ("Murray" → Charles Murray vs Murray Rothbard), and no
staging area that keeps LLM output visibly separate from curated knowledge.

This change creates that intake path while preserving the project philosophy:
the LLM proposes, the code validates, the human curates.

## What Changes

- **cli-layer (ADDED requirement):** expose `oc queue` with `add`, `list`, and
  `process` subcommands. `add` appends a typed intention to `_meta/queue.md`
  (`--tipo autor|obra|concepto`, optional `--contexto`, optional `--autor` for
  obras). `list` reports queue state. `process` is dry-run by default (no LLM,
  no config, lists pending; exit 1 if pending) and with `--apply` resolves
  pending items via LLM, persists state transitions, and writes validated draft
  profiles to `_meta/queue_drafts/`. Ambiguity is interactive on TTY (or
  `--no-input` / non-TTY marks `necesita_clarificación`). Missing config on
  `--apply` exits 2 suggesting `oc setup`.
- **core-queue (new capability):** deterministic queue-file grammar/parser,
  five-state model (`pendiente`, `procesado`, `necesita_clarificación`,
  `ya_existe`, `error`), existing-profile detection reusing shared
  `normalizar_autor`/slug logic, ambiguity resolution protocol, draft
  generation/validation/write (no overwrite), a configurable compliance notice
  (`compliance.framework`, default generic; `--no-compliance` suppresses it),
  content-failure isolation, and idempotent mutations.
- **perfil-schema (new capability):** `PerfilDraft`/`ObraDraft` Pydantic models
  (`extra="forbid"`) that gate draft frontmatter persistence; drafts carry
  `estado: pendiente_revision`, `origen: queue`, `candidatos_propuestos`, and
  `contexto`.

## Capabilities

### New Capabilities
- `core-queue`: deterministic intention queue, resolution, and draft generation.
- `perfil-schema`: Pydantic schema for queue draft profile frontmatter.

### Modified Capabilities
- None.

## Impact

- `schemas/perfil.py` (new): `PerfilDraft`, `ObraDraft`.
- `core/queue.py` (new): parser/serializer, state machine, add/list/process.
- `cli/config.py`: extend `AppConfig` with an optional `compliance` section
  (`framework`, `custom_notice`, `extra="forbid"`).
- `cli/main.py`: `queue` command group (add/list/process, `--no-compliance`).
- `tests/core/test_queue.py`, `tests/cli/test_queue.py` (FASE 2).
- `docs/commands.md` regenerated (FASE 2).
- No changes to `core/generation/profile.py`, `core/generation/profile_merger.py`,
  `core/generation/enrichment.py`, `core/names.py`, `core/query.py`, or
  `core/ingestion/converters.py`. No new dependencies.
