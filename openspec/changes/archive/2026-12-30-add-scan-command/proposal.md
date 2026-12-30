# Proposal: add-scan-command

## Why

OpenCurator can add intentions manually (`oc queue add`) and resolve them
with the LLM (`oc queue process`), but a curator writing notes in an
Obsidian vault already expresses intentions through wikilinks
(`[[Charles Murray]]`) and inline markers (`$Murray Rothbard$`). Those
signals are never harvested: every entity has to be retyped into the queue.
We need a deterministic, fast bridge from the vault's existing link syntax
to `_meta/queue.md` that never calls the LLM.

## What Changes

- **core-scan (new capability):** `core/scan.py` becomes the single
  implementation of link-based entity extraction: regex parsing of
  `[[...]]` and `$...$`, recursive traversal with fixed exclusions, and
  deduplication against `_meta/perfiles/` and `_meta/queue.md`, all of it
  pure and offline.
- **cli-layer (ADDED requirement):** `oc scan <path>` analyzes a file or a
  directory in dry-run by default, reports counters as a Rich table, and
  appends missing entities as `pendiente` items only with `--apply`.

## Capabilities

### New Capabilities
- `core-scan`

### Modified Capabilities
- `cli-layer`

## Impact

- New: `core/scan.py`, `tests/core/test_scan.py`, `tests/cli/test_scan.py`
- Modified: `cli/main.py` (top-level `scan` command), `docs/commands.md`
  (regenerated)
- Reused unchanged: `core/queue.py` (`añadir_item`, `leer_items`,
  `clave_entidad`, `clave_para_dedupe`, `perfil_existe`, `validar_entidad`),
  `core/names.py`
- No new dependencies.
