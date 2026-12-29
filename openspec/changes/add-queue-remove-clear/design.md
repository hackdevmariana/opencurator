# Design: add-queue-remove-clear

## Placement

- `core/queue.py`: two new pure-ish functions, `eliminar_item(ruta_proyecto,
  indice)` and `limpiar_cola(ruta_proyecto, estados)`, reusing
  `_leer_estado_lineas` and the line-preserving `_escribir_estado`. No Rich, no
  Typer, no LLM, no config. An out-of-range index raises `ValueError`.
- `cli/main.py`: `queue_app.command("remove")` and
  `queue_app.command("clear")`, wrapped with `_manejar_errores`; `_tabla_queue`
  gains a leading `#` column. Thin adapter: parse args, delegate to core,
  render Rich.
- `tests/core/test_queue_core.py`, `tests/cli/test_queue.py` (keep unique
  basenames).

## Indexing contract

The 1-based index is shared by `list` and `remove`: it is the ordinal position
of the parsed item in `leer_items()` order (file order, skipping blank and `#`
comment lines). Comments and blank lines do not consume an index. Indices shift
after a removal; they are never persisted in `_meta/queue.md`.

## Removal semantics

- `remove <index>` deletes exactly the line of the item at `indice`; out of
  bounds or non-positive → `ValueError` → red error + exit 2.
- `clear` requires exactly one mode flag; zero or multiple flags → red error
  listing `--all`, `--processed`, `--errors` + exit 2.
  - `--processed`: states `procesado` and `ya_existe`.
  - `--errors`: state `error`.
  - `--all`: every state.
- `--processed` and `--errors` execute without a prompt.
- `--all` with at least one `pendiente` item:
  - TTY: `Confirm.ask` showing the TOTAL item count and, in parentheses, how
    many are `pendiente` (e.g. "Se eliminarán 6 ítems de la cola, incluidos 3
    pendientes. ¿Continuar? (y/N)"); decline → yellow
    `Cancelado. No se modificó la cola.` + exit 0; accept → delete all items.
  - `--yes` skips the prompt.
  - Non-TTY without `--yes`: red error suggesting `--yes` + exit 2.
- `--all` with no `pendiente` items: executes without a prompt.
- No matching items → yellow message, no write, exit 0 (invariant: "no hay nada
  que hacer" is success, not error).

## Preservation and boundaries

- Header, `#` comments, blank lines, and all non-target item lines stay
  byte-identical (including line endings). The mechanism is the same used by
  `process --apply`: keep raw `lineas` and drop/replace only targeted indices.
- Removing a queue item never deletes `_meta/queue_drafts/<slug>.md`,
  `_meta/queue_drafts/errors/<slug>.md`, or `_meta/perfiles/<slug>.md`.
- Malformed queue lines still fail at parse time with a red error identifying
  the line number and exit 2 for `remove` and `clear` too.
- Uninitialized project (`_meta/` absent) still fails with red `oc init` hint
  and exit 2, covered by the existing `oc queue` scenario.
- No `config.yaml` and no LLM are loaded by `remove` or `clear`.

## Styling and exit codes

- Green `✓ Eliminado: [tipo] Entidad` / `✓ N ítems eliminados`.
- Yellow `No hay items que eliminar.` / `Cancelado. ...`.
- Red `Error: ...` + exit 2 for invalid index, invalid/missing flags, missing
  confirmation in non-TTY, malformed queue, or uninitialized project.
- Trailing newline preserved when the last line is removed (the file may keep
  only its header/comments).

## Impact on existing tests

Adding the `#` column to `_tabla_queue` changes the output contract of
`oc queue list` from 5 columns to 6 columns. The existing `list` tests from
`add-queue-command` (scenario "list shows states and context without LLM")
MUST be updated in FASE 2 (task 2.3) to expect the new leading `#` column.
This is a backward-compatible additive change to the display, but test
assertions that check column count/order MUST be revised in the same task
that adds the column, not left for task 2.6 to discover as a failure.

## Out of scope

- Editing or rewriting item contents in place, reordering, undo, `--dry-run`
  for `remove`/`clear`, deleting drafts/profiles, persisting an index field in
  `_meta/queue.md`, or confirmation prompts for `--processed`/`--errors`.
