## ADDED Requirements

### Requirement: verification MUST emit deterministic per-file progress events
The core verification batch (`verificar_terceros`) SHALL expose an optional progress hook that receives plain-data events (no Rich/Typer dependency) so a caller can render progress without changing verification semantics.

The hook MUST be optional; when absent, behavior, results and avisos MUST be identical to current behavior.

For a run, let `Y` be the number of processable target files: files under `_meta/queue_drafts/*.md` then `_meta/perfiles/*.md` (sorted, each group in deterministic name order), after `--entity` filtering, that have parseable YAML frontmatter and a recognized `tipo` (`autor`, `obra`, `concepto`; a missing `tipo` counts as `concepto`, matching current behavior). Files without frontmatter and files with an unrecognized `tipo` are excluded from `Y` and MUST NOT emit progress events.

The batch MUST emit events in two phases over the same `Y`:
- `Resolviendo` (resolution): one event per processable file, monotonic `x = 1..Y`, in this deterministic order: autor/concepto targets in targets order (Pass 1), then obra targets in targets order (Pass 2). Each processable file emits exactly one resolution event.
- `Aplicando` (apply): events for each processable file in targets order (the same order as final results). For a file with no frontmatter `obras` list to verify, exactly one event. For a file with a non-empty `obras` list, one event at the start of that file's apply work with `obras_k = 0, obras_n = N` (where `N` is the number of obra entries actually verified: entries with a non-empty `titulo`), then one event per obra processed as `obras_k` advances 1..N; no per-HTTP-call events. The apply counter `x` advances 1..Y by file (one file = one x value).

When `Y = 0` the hook MUST receive no events. Events MUST be deterministic for the same inputs (independent of network timing/cache hits). Dry-run (`aplicar=False`) and apply (`aplicar=True`) MUST emit identical event sequences.

#### Scenario: resolution emits one monotonic event per processable file
- **WHEN** `verificar_terceros` runs over N processable files (a mix of autor/concepto and obra targets)
- **THEN** the hook receives exactly N `Resolviendo` events with `x` = 1..N and the same `Y = N`, in order: autor/concepto files in targets order followed by obra files in targets order, each carrying the entity name used for the file

#### Scenario: apply emits one event per file in targets order
- **WHEN** `verificar_terceros` runs over N processable files
- **THEN** after resolution the hook receives `Aplicando` events that cover each file in targets order with `x` = 1..N and `Y = N`, and every processable file produces exactly one apply `x`

#### Scenario: obras sub-events advance only on obra count changes
- **WHEN** a file's frontmatter contains an `obras` list with N verifiable entries
- **THEN** the apply phase emits one event for that file with `obras_k = 0, obras_n = N` and then one event per verified obra advancing `obras_k` to 1..N, with no extra events per HTTP call inside an obra verification

#### Scenario: file without obras emits a single apply event
- **WHEN** a processable file has no frontmatter `obras` list to verify
- **THEN** the apply phase emits exactly one event for that file (no `obras_k/obras_n` progression)

#### Scenario: no-frontmatter and unrecognized tipo are excluded
- **WHEN** a target has no parseable YAML frontmatter or has an unrecognized `tipo`
- **THEN** it is excluded from `Y`, emits no progress events, and keeps its current behavior (post-run aviso for missing frontmatter; silent skip for unrecognized tipo)

#### Scenario: zero processable files emit nothing
- **WHEN** there are no processable targets (`Y = 0`)
- **THEN** the hook receives no events and the result is unchanged

#### Scenario: dry-run and apply emit identical sequences
- **WHEN** the same fixture is verified with `aplicar=False` and with `aplicar=True`
- **THEN** the emitted event sequences are identical

#### Scenario: no hook preserves current behavior
- **WHEN** `verificar_terceros` is called without a progress hook
- **THEN** results and avisos are identical to current behavior and no progress side effects occur
