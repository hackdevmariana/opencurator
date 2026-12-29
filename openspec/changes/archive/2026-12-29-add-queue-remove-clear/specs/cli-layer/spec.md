## ADDED Requirements

### Requirement: the CLI MUST support removing and clearing queue items
The CLI MUST expose `oc queue remove <index>` and `oc queue clear` as
subcommands of the `oc queue` group that edit `_meta/queue.md` inside an
initialized project without requiring `config.yaml` or an LLM. Both commands
MUST NOT touch `_meta/queue_drafts/` or `_meta/perfiles/`.

`list` MUST display a 1-based `#` index column: the index is the row position
of the item in the `list` output, computed in file order over parsed items
(comments and blank lines excluded). `remove` MUST accept that integer index
and delete the corresponding item line; on success it MUST print a green
confirmation naming the removed item (e.g. `✓ Eliminado: [autor] David`) and
exit 0. If the index is not a positive integer or is out of bounds, `remove`
MUST print a red error identifying the invalid index and exit 2. Untouched
lines MUST remain byte-stable.

`clear` MUST require exactly one mode flag: `--all` (remove every item),
`--processed` (remove items in state `procesado` or `ya_existe`), or `--errors`
(remove items in state `error`). With no flag, or with more than one mode flag,
`clear` MUST print a red error listing the valid flags and exit 2. `--processed`
and `--errors` MUST execute without confirmation. When `--all` targets a queue
containing at least one `pendiente` item, `clear` MUST confirm interactively in
a TTY (showing how many pending items would be deleted); declining MUST print a
yellow cancellation message and exit 0 without writing. With `--yes` the
confirmation MUST be skipped. Without a TTY and without `--yes`, `clear --all`
on a queue with pending items MUST print a red error suggesting `--yes` and
exit 2. If no item matches the selected mode, `clear` MUST print a yellow
message and exit 0 without writing. Both commands MUST preserve comments,
blank lines, and the file header byte-stable.

#### Scenario: remove deletes the indexed item and confirms
- **WHEN** `oc queue remove 2` targets the second row shown by `oc queue list`
- **THEN** that item line is deleted, `✓ Eliminado: [autor] David` is printed, and the command exits 0

#### Scenario: remove with an out-of-bounds index fails
- **WHEN** the user runs `oc queue remove 99` on a queue with fewer items
- **THEN** a red error identifying the invalid index is printed and the command exits 2

#### Scenario: remove preserves untouched lines
- **WHEN** `oc queue remove 1` deletes one item among comments and other items
- **THEN** the remaining lines, including comments and the header, remain byte-identical

#### Scenario: list shows a 1-based index usable by remove
- **WHEN** the user runs `oc queue list` on a non-empty queue
- **THEN** each row shows a `#` column with consecutive 1-based indices matching file order

#### Scenario: clear requires an explicit mode flag
- **WHEN** the user runs `oc queue clear` with no flags, or with two mode flags
- **THEN** a red error listing `--all`, `--processed` and `--errors` is printed and the command exits 2

#### Scenario: clear processed removes only terminal cleanup states
- **WHEN** `oc queue clear --processed` runs on a queue with `procesado`, `ya_existe`, and `pendiente` items
- **THEN** only the `procesado` and `ya_existe` lines are removed, the `pendiente` line remains byte-identical, and the command exits 0 without prompting

#### Scenario: clear errors removes only error items
- **WHEN** `oc queue clear --errors` runs on a queue with `error` and `pendiente` items
- **THEN** only the `error` lines are removed and the command exits 0

#### Scenario: clear all confirms before deleting pending items
- **WHEN** `oc queue clear --all` runs in a TTY on a queue containing `pendiente` items
- **THEN** a confirmation prompt showing the TOTAL item count and the pending count (e.g. "Se eliminarán 6 ítems de la cola, incluidos 3 pendientes. ¿Continuar? (y/N)") is displayed; declining prints a yellow cancellation and exits 0 without writing, accepting removes all items and exits 0

#### Scenario: clear all without TTY requires --yes
- **WHEN** `oc queue clear --all` runs without a TTY (no `--yes`) on a queue with `pendiente` items
- **THEN** a red error suggesting `--yes` is printed and the command exits 2 without writing

#### Scenario: clear with nothing to remove exits 0
- **WHEN** `oc queue clear --errors` runs on a queue with no `error` items
- **THEN** a yellow message is printed, the file is unchanged, and the command exits 0

#### Scenario: remove and clear reject a malformed queue file
- **WHEN** `oc queue remove 1` or `oc queue clear --processed` reads a line that does not match the canonical grammar
- **THEN** a red error identifying the malformed line is printed and the command exits 2
