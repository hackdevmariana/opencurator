# Proposal: add-queue-remove-clear

## Why

`oc queue` provides `add`, `list`, and `process`, but offers no way to discard
mistaken intentions (typos, generic names like "david") or to clean up
`procesado`/`ya_existe`/`error` rows from `_meta/queue.md`. Curators currently
have to hand-edit the checklist file, which is error-prone and can damage the
header, comments, or untouched lines. This change adds index-based removal and
state-based clearing with explicit safety for destructive `--all`.

## What Changes

- **cli-layer (ADDED requirement):** expose `oc queue remove <index>` and
  `oc queue clear`, display a 1-based `#` index column in `oc queue list`, and
  define their exit codes, confirmation rules, and messages. `remove` deletes
  the item at the 1-based row index shown by `list` (red error + exit 2 when out
  of bounds). `clear` requires exactly one explicit mode flag: `--all`,
  `--processed` (`procesado`/`ya_existe`), or `--errors` (`error`). `--all` on a
  queue with `pendiente` items requires interactive confirmation in a TTY or
  `--yes` (red exit 2 without TTY and without `--yes`; declining is exit 0 with
  no write). Both commands require no `config.yaml` or LLM.
- **core-queue (ADDED requirement):** index-based removal and state-filtered
  clearing driven by the same 1-based ordering as `list`, preserving header,
  comments, blanks, and non-target lines byte-stable; never deleting drafts or
  profiles.

## Capabilities

### New Capabilities
- None.

### Modified Capabilities
- `cli-layer`: new requirement for `oc queue remove`/`oc queue clear` and the
  `#` index column in `oc queue list`.
- `core-queue`: new requirement for index-based removal and state-filtered
  clearing with byte-stable preservation.

## Impact

- `core/queue.py`: add `eliminar_item` / `limpiar_cola` reusing the existing
  `_leer_estado_lineas` and line-preserving write path.
- `cli/main.py`: add `remove` and `clear` to `queue_app`; add the `#` column to
  `_tabla_queue`.
- `tests/core/test_queue_core.py`, `tests/cli/test_queue.py`: new tests.
- `docs/commands.md` regenerated.
- No changes to `schemas/perfil.py`, `cli/config.py`, the LLM paths, or
  `core/ingestion/converters.py`. No new dependencies.
