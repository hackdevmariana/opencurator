## ADDED Requirements

### Requirement: the CLI MUST support retyping queue items
The CLI MUST expose `oc queue retype <index> --tipo <nuevo_tipo>` as a
subcommand of the `oc queue` group that edits `_meta/queue.md` inside an
initialized project without requiring `config.yaml` or an LLM, and MUST NOT
touch `_meta/queue_drafts/` or `_meta/perfiles/`.

`<index>` MUST be the 1-based index shown by `oc queue list` (file order over
parsed items, comments and blank lines excluded). `--tipo` MUST be required and
MUST accept only `autor`, `obra`, `concepto`. Only a single index is accepted.

Validation MUST be deterministic in this order: (1) project initialized,
(2) `--tipo` value, (3) index is an integer string (`int()` conversion;
a non-integer string fails here), (4) read/parse queue (a malformed line aborts
here, before index resolution), (5) index in range 1..N (integer ≤0 or >N fails
here; N comes from the parsed item list), (6) same-type no-op, (7) duplicate
check, (8) mutation. G1: malformed-line detection happens during read/parse and
therefore precedes range resolution (N is only knowable after parsing). G2:
`"0"`/`"-1"` are integer strings (pass step 3) and fail as out-of-range at step 5.

- Project not initialized → red `No se encontró '_meta/'. Ejecuta 'oc init' primero.`, exit 2.
- `--tipo` invalid → red `Tipo '<x>' inválido; valores permitidos: autor, obra, concepto`, exit 2.
- Index not an integer string → red `Índice inválido: '<s>'. Usa un número entero positivo.`, exit 2.
- Index out of range (integer ≤0 or >N, including empty queue) → red `Índice <n> fuera de rango (la cola tiene <m> ítem(s)).`, exit 2.
- Malformed queue line → red error identifying the line (parser message), exit 2.
- Same type → yellow `Aviso: el ítem ya es de tipo <tipo>.`, exit 0, no write.
- Duplicate active target → yellow `Aviso: ya existe en la cola: <existing line>` (canonical serialization of the existing item, mirror `add`), exit 0, no write.

On success the command MUST print, after any warnings, the green confirmation
`✓ Cambiado tipo: [<old tipo>] <entidad> → [<new tipo>] <entidad>` and exit 0.
Warnings MUST be yellow and printed BEFORE the confirmation. When several apply,
they MUST be emitted in this fixed order (G3): (1) procesado, (2) obra→non-obra
`autor`-meta removal, (3) stale state (`necesita_clarificación`/`error`).
- item in state `procesado`: `Aviso: el ítem está procesado; el borrador existente no se regenera.`
- change from `obra` to a non-`obra` type (the `autor` metadata is removed): `Aviso: se eliminó la meta 'autor: <valor>' (solo válida en ítems obra).`
- item in state `necesita_clarificación` or `error`: `Aviso: El ítem conserva estado '<estado>' del tipo anterior; 'oc queue process' no lo re-evaluará hasta que se resetee a 'pendiente'.`

`retype` MUST work on items in any of the five states. Untouched lines MUST
remain byte-stable.

#### Scenario: successful retype confirms with the exact message
- **WHEN** the user runs `oc queue retype 1 --tipo concepto` on an `[autor]` item
- **THEN** `✓ Cambiado tipo: [autor] Murray Rothbard → [concepto] Murray Rothbard` is printed in green and the command exits 0

#### Scenario: an out-of-bounds index fails
- **WHEN** the user runs `oc queue retype 99 --tipo obra` on a queue with fewer items
- **THEN** a red error identifying the invalid index is printed and the command exits 2 without writing

#### Scenario: an invalid type fails listing the valid values
- **WHEN** the user runs `oc queue retype 1 --tipo magazine`
- **THEN** a red error listing `autor, obra, concepto` is printed and the command exits 2

#### Scenario: same type warns and exits 0 without writing
- **WHEN** the user runs `oc queue retype 1 --tipo autor` on an item already typed `autor`
- **THEN** a yellow `Aviso: el ítem ya es de tipo autor.` is printed, the file is unchanged, and the command exits 0

#### Scenario: retype works without config.yaml or LLM
- **WHEN** the user runs `oc queue retype 1 --tipo concepto` in an initialized project that has no `config.yaml`
- **THEN** the command succeeds, exits 0, and no LLM configuration is requested

#### Scenario: retyping a processed item warns about the draft
- **WHEN** the user retypes an item in state `procesado`
- **THEN** a yellow warning states that the existing draft is not regenerated, the queue line changes type only, and the command exits 0

#### Scenario: obra to non-obra warns and the result stays parseable
- **WHEN** the user runs `oc queue retype 1 --tipo autor` on an `obra` item carrying `autor: <valor>`
- **THEN** a yellow warning names the removed `autor` metadata, the resulting line has no `autor` metadata, `oc queue list` still renders the queue, and the command exits 0

#### Scenario: retyping a parked or error item warns about stale state
- **WHEN** the user retypes an item in state `necesita_clarificación` (or `error`)
- **THEN** a yellow warning states that the state is kept and `oc queue process` will not re-evaluate the item until it is reset to `pendiente`, and the command exits 0

#### Scenario: a duplicate active target is not written
- **WHEN** the type change would collide with another active item (same type, same normalized entity)
- **THEN** a yellow warning names the existing line, the file is unchanged, and the command exits 0

#### Scenario: retype rejects a malformed queue file
- **WHEN** `oc queue retype 1 --tipo obra` reads a line that does not match the canonical grammar
- **THEN** a red error identifying the malformed line is printed and the command exits 2

#### Scenario: a missing --tipo is a usage error
- **WHEN** `oc queue retype 1` is invoked without `--tipo`
- **THEN** Typer reports `Missing option '--tipo'` as a usage error and the command exits 2 without writing

#### Scenario: retyping is visible in oc queue list
- **WHEN** an item is retyped successfully and `oc queue list` runs afterwards
- **THEN** the list shows the item under the new type (and the same 1-based index)
