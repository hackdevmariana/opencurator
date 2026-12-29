## ADDED Requirements

### Requirement: the CLI MUST expose a queue command
The CLI MUST expose an `oc queue` command group with `add`, `list`, and
`process` subcommands that manage a persistent intention queue at
`_meta/queue.md` inside an initialized project. `add` and `list` MUST NOT
require `config.yaml` or an LLM. `process` MUST NOT require `config.yaml` or an
LLM in dry-run mode; `process --apply` MUST require a valid `config.yaml` and
MUST fail with a red message suggesting `oc setup` (exit 2) when it is missing.
`_meta/` and the queue file MUST be created on demand by `add` when the project
is initialized.

`add` MUST accept a positional entity name, `--tipo` (`autor` | `obra` |
`concepto`, default `autor`), optional `--contexto TEXT`, and optional
`--autor TEXT` (valid only when `--tipo obra`, otherwise exit 2). It MUST
append a canonical pending checklist line. If an item with the same type and
the same normalized entity (using the shared author/name normalization used by
profile detection) already exists in state `pendiente` or
`necesita_clarificación`, `add` MUST print a yellow warning, MUST NOT duplicate
the line, and MUST exit 0. If the same entity exists only as `procesado`,
`ya_existe`, or `error`, `add` MUST append a new pending item (re-queue).

`list` MUST render the queue items with their type, entity, state, context, and
result (draft path / candidates / error detail). It MUST show an empty queue as
a yellow "No hay items en la cola." message and exit 0.

`process` MUST be dry-run by default: it MUST list pending items that would be
processed, write nothing, call no LLM, and require no config. When at least one
pending item exists it MUST exit 1; when none exist it MUST print a yellow
message and exit 0. With `--apply` it MUST process only `pendiente` items in
file order, persist state transitions to `_meta/queue.md`, and write validated
drafts under `_meta/queue_drafts/`. Items in `error` MUST NOT be retried
automatically. `--no-input` MUST force non-interactive ambiguity handling; a
non-TTY stdin MUST also be treated as non-interactive. `process` MUST accept
`--no-compliance`, which suppresses the compliance HTML comment in drafts
generated during `--apply`.

Exit codes for `process --apply`: exit 0 when no item ended in `error` (including
runs that produced only `necesita_clarificación` or `ya_existe` outcomes); exit
1 when any item ended in `error`; exit 2 for execution/configuration failures
(missing project/config, malformed queue file, LLM infrastructure unreachable).

#### Scenario: add appends a pending author item
- **WHEN** the user runs `oc queue add "Charles Murray" --tipo autor` in an initialized project
- **THEN** `_meta/queue.md` contains a pending line for `[autor] Charles Murray` and the command exits 0

#### Scenario: add accepts manual-compatible context and obra author
- **WHEN** the user runs `oc queue add "El apogeo del capitalismo" --tipo obra --autor "Werner Sombart" --contexto "edición alemana"`
- **THEN** the appended line serializes the obra, the author metadata, and the context using the canonical `key: value` / ` · ` grammar and the command exits 0

#### Scenario: duplicate pending item is not duplicated
- **WHEN** `oc queue add "Charles Murray" --tipo autor` is run and a pending or `necesita_clarificación` item for the same normalized entity and type already exists
- **THEN** the command prints a yellow warning, does not add a second line, and exits 0

#### Scenario: processed item can be re-queued
- **WHEN** `oc queue add "Charles Murray" --tipo autor` is run and the entity exists only as `procesado` (or `ya_existe`/`error`)
- **THEN** the command appends a new pending item and exits 0

#### Scenario: invalid type or invalid autor flag fails
- **WHEN** the user runs `oc queue add "X" --tipo foo` or passes `--autor` with a non-obra type
- **THEN** the command prints a red error listing/identifying the valid usage and exits 2

#### Scenario: list shows states and context without LLM
- **WHEN** the user runs `oc queue list` on a queue containing pending, clarification, processed, ya_existe, and error items
- **THEN** the output shows each item's type, entity, state, context, and result and the command exits 0 without requiring config or an LLM

#### Scenario: list on an empty queue exits 0
- **WHEN** the user runs `oc queue list` and no queue items exist
- **THEN** the command prints a yellow "No hay items en la cola." message and exits 0

#### Scenario: process dry-run lists pending items without LLM or config
- **WHEN** the user runs `oc queue process` without `--apply` on a queue with pending items
- **THEN** it lists the pending items, writes no files, calls no LLM, does not require `config.yaml`, and exits 1

#### Scenario: process dry-run with no pending items exits 0
- **WHEN** the user runs `oc queue process` without `--apply` and the queue has no pending items
- **THEN** the command prints a yellow message and exits 0

#### Scenario: process apply requires config
- **WHEN** the user runs `oc queue process --apply` and `config.yaml` is missing
- **THEN** the command prints a red error suggesting `oc setup` and exits 2

#### Scenario: apply marks an existing profile as ya_existe without calling the LLM
- **WHEN** `oc queue process --apply` processes a pending item whose entity already exists in `_meta/perfiles/`
- **THEN** the item becomes `ya_existe` with a processed date, no draft is written, no LLM call is made, and the command exits 0 (unless another item ended in `error`)

#### Scenario: apply generates a validated draft and marks processed
- **WHEN** `oc queue process --apply` processes a resolvable pending item whose profile does not exist
- **THEN** it writes `_meta/queue_drafts/<slug>.md` whose frontmatter validates as `PerfilDraft` and whose body contains the compliance HTML comment configured for the run (generic by default; the FJHSB notice when `compliance.framework` is `"fjhsb"`; absent with `--no-compliance`) and the Referencias placeholder, marks the item `procesado` with the draft path, and exits 0

#### Scenario: --no-compliance writes drafts without a compliance notice
- **WHEN** `oc queue process --apply --no-compliance` processes a resolvable pending item
- **THEN** the draft is written without any compliance HTML comment, the item is marked `procesado`, and the command exits 0

#### Scenario: ambiguity prompts in TTY and records clarification non-interactively
- **WHEN** `oc queue process --apply` encounters an ambiguous item
- **THEN** in an interactive TTY without `--no-input` it prompts the user to choose among the proposed candidates and records the chosen/resolved entity; in non-interactive mode or with `--no-input` it marks the item `necesita_clarificación` with the candidates, makes no draft, continues with the next item, and the run exits 0 (unless another item ended in `error`)

#### Scenario: LLM or validation failure saves raw diagnostic and continues
- **WHEN** `oc queue process --apply` receives an unparseable LLM answer or a draft that fails Pydantic validation
- **THEN** it saves the raw/invalid payload under `_meta/queue_drafts/errors/<slug>.md` as diagnostic-only content, marks the item `error` with a detail, continues processing remaining pending items, and exits 1

#### Scenario: infrastructure LLM failure aborts without corrupting pending items
- **WHEN** the LLM call fails due to an unreachable/transport infrastructure error during `oc queue process --apply`
- **THEN** the command reports a red execution error and exits 2, leaving the current item `pendiente` (items already transitioned keep their new state)

#### Scenario: existing draft is never overwritten
- **WHEN** `oc queue process --apply` resolves an item whose target draft path already exists
- **THEN** it prints a yellow warning, does not overwrite the draft, marks the item `procesado` pointing to the existing draft, and continues

#### Scenario: malformed queue line fails with exit 2
- **WHEN** `oc queue add|list|process` reads a `_meta/queue.md` line that does not match the canonical grammar
- **THEN** the command prints a red error that identifies the malformed line and exits 2

#### Scenario: an uninitialized project fails clearly
- **WHEN** the user runs any `oc queue` subcommand outside an initialized project
- **THEN** the command prints a red error suggesting `oc init` and exits 2
