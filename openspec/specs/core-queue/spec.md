# core-queue Specification

## Purpose
TBD - created by archiving change add-queue-command. Update Purpose after archive.
## Requirements
### Requirement: the queue file MUST use a deterministic checklist grammar
The core MUST read and write `_meta/queue.md` as a flat UTF-8 Markdown checklist.
Blank lines and lines starting with `#` MUST be ignored. Every other line MUST be
a queue item matching this canonical grammar:

`- [ ] [<tipo>] <entidad>( — <meta>( · <meta>)*)?`
`- [x] [<tipo>] <entidad>( — <meta>( · <meta>)*)?`

Where `<tipo>` is one of `autor`, `obra`, `concepto`; `<entidad>` is a
non-empty trimmed string that MUST NOT contain `]` or the delimiter ` — `;
and each `<meta>` is `key: value` with `key` in
`contexto | autor | estado | procesado | borrador | candidatos | detalle`.

The parser MUST split the entity at the first ` — ` boundary and MUST parse
meta values by recognized ` · <known-key>: ` boundaries (deterministic, no LLM).
A line that does not conform MUST raise a `ValueError` identifying the line.
Serialization MUST emit the same canonical form (space-dash-space before the
first meta, ` · ` between metas, `key: value` for every meta including
`procesado`).

#### Scenario: a canonical pending line round-trips
- **WHEN** the queue contains `- [ ] [autor] Charles Murray — contexto: anarcocapitalismo, propiedad`
- **THEN** parsing yields type `autor`, entity `Charles Murray`, state `pendiente`, and the context value, and serializing it back reproduces the canonical line

#### Scenario: a malformed line is rejected
- **WHEN** a queue line is missing the type bracket, uses an unknown type, contains an unknown meta key, or otherwise breaks the grammar
- **THEN** parsing raises a `ValueError` that identifies the malformed line

#### Scenario: comment and blank lines are ignored
- **WHEN** the queue file contains `#` comment lines and blank lines interleaved with valid items
- **THEN** the parser ignores them and returns only the parsed items

### Requirement: queue items MUST carry exactly one of five states
The core MUST represent each item with exactly one state: `pendiente`,
`procesado`, `necesita_clarificación`, `ya_existe`, or `error`. State MUST be
derived deterministically from the checkbox and the `estado:` meta:
- `[ ]` and no `estado:` meta → `pendiente`
- `[ ]` and `estado: necesita_clarificación` → `necesita_clarificación` (MUST carry `candidatos`)
- `[ ]` and `estado: error` → `error` (MUST carry `detalle`)
- `[x]` and no `estado:` meta and a `procesado:` meta → `procesado` (MUST carry `borrador`)
- `[x]` and `estado: ya_existe` → `ya_existe` (MUST carry `procesado`)

Any other combination MUST be rejected as a parse error.

#### Scenario: the five states round-trip
- **WHEN** items in each of the five states are serialized and parsed
- **THEN** each round-trips to the same state and required metadata

#### Scenario: an inconsistent state combination is rejected
- **WHEN** a line combines a checkbox and metadata inconsistently (for example `[x]` with `estado: error`, or `[ ]` with a `borrador` but no clarification/error state)
- **THEN** parsing raises a `ValueError`

### Requirement: process MUST detect existing profiles without calling the LLM
Before resolving an item with the LLM, the core MUST determine whether the
entity already exists in `_meta/perfiles/`. A profile exists when a file named
`<slug>.md` exists for the entity slug, or when the entity's normalized form
matches the normalized `entidad` or any `variante` of an existing profile using
the shared `normalizar_autor` normalization from `core/names.py` (the same
function used by merge-profiles and profile generation). Author-variant matching
applies to author profiles; obra/concepto detection MUST at least match by slug.

When a match exists the item MUST become `ya_existe` with a `procesado` date,
no draft MUST be written, and no LLM MUST be called. This is a curation-integrity
rule: existing curated profiles are never regenerated or overwritten by the queue.

#### Scenario: an existing profile by slug is detected
- **WHEN** a pending author item resolves to an entity whose slug already exists under `_meta/perfiles/`
- **THEN** the result is `ya_existe`, no LLM is called, and no draft is written

#### Scenario: an existing author variant is detected through shared normalization
- **WHEN** a pending author item names "Murray N. Rothbard" and `_meta/perfiles/murray-rothbard.md` declares a matching normalized variant
- **THEN** the result is `ya_existe` using the same normalization as merge-profiles and no LLM is called

#### Scenario: a missing profile is not marked ya_existe
- **WHEN** no profile file or variant matches the entity
- **THEN** the item remains eligible for LLM resolution/drafting

### Requirement: process MUST resolve ambiguity explicitly and persist clarification state
For each pending item, the core MUST obtain an LLM resolution that proposes the
resolved entity and a list of candidate entities. The prompt MUST include the
item's type and context when present. When the resolution is ambiguous (more
than one plausible candidate and no confident single resolution given the
context), the core MUST NOT generate a draft.

In interactive mode (TTY stdin and `no_input` is false) the core MUST surface
the candidates and require an explicit user choice (or skip) before proceeding.
In non-interactive mode (non-TTY or `no_input` is true) the core MUST mark the
item `necesita_clarificación`, persist the candidates in the queue line, and
continue with the next item.

When a resolution is confirmed (single candidate, or user-chosen candidate), the
chosen entity MUST be used as the draft entity and the proposed candidates MUST
be recorded in the draft frontmatter as `candidatos_propuestos` when ambiguity
was involved.

#### Scenario: an ambiguous item is clarified interactively
- **WHEN** resolution returns candidates "Charles Murray" and "Murray Rothbard" in interactive mode
- **THEN** the user is prompted to choose, the chosen entity is drafted, and the draft frontmatter records both candidates in `candidatos_propuestos`

#### Scenario: an ambiguous item is parked non-interactively
- **WHEN** resolution is ambiguous and the process runs non-interactively or with `--no-input`
- **THEN** the item is marked `necesita_clarificación` with the candidates, no draft is written, and processing continues

#### Scenario: context disambiguates without prompting
- **WHEN** an item carries context that allows a single confident resolution
- **THEN** the core drafts the resolved entity without prompting and without marking clarification

### Requirement: process MUST generate a validated draft profile and never overwrite
The core MUST generate a draft from LLM general knowledge (not from corpus
documents) for a resolved item whose profile does not exist and whose draft path
does not exist. The draft body MUST contain a compliance HTML comment at the top
(content determined by `compliance.framework` in `config.yaml`, per the
"compliance framework MUST be configurable via config.yaml" requirement), the
sections `## Resumen`, `## Ideas clave / Contribuciones`,
`## Obras mencionadas`, and a `## Referencias` section whose content is exactly
`_(pendiente de oc enrich-profiles)_`.

Before writing, the core MUST validate the frontmatter with the `PerfilDraft`
Pydantic model (including `estado: pendiente_revision`, `origen: queue`,
`candidatos_propuestos`, and `contexto` when present). The core MUST NOT write a
file whose frontmatter fails validation.

If the target draft path already exists, the core MUST NOT overwrite it; it MUST
emit a yellow warning and mark the item `procesado` pointing to the existing
draft. If the queue item was already `procesado`/`ya_existe`/`error`, `process`
MUST skip it (only `pendiente` items are processed).

#### Scenario: a valid draft is written with validated frontmatter and sections
- **WHEN** drafting returns valid sections for a resolved, non-existing entity
- **THEN** `_meta/queue_drafts/<slug>.md` is written with frontmatter that validates as `PerfilDraft` (`estado: pendiente_revision`, `origen: queue`) and a body containing the four profile sections and the Referencias placeholder

#### Scenario: an invalid draft is not written
- **WHEN** the drafted frontmatter fails `PerfilDraft` validation
- **THEN** no draft file is written at the target path and the item is treated as an error

#### Scenario: an existing draft blocks overwriting
- **WHEN** the target draft file already exists
- **THEN** the core does not overwrite it, warns, and marks the item processed referencing the existing path

### Requirement: compliance framework MUST be configurable via config.yaml
The system MUST read `compliance.framework` from `config.yaml` to determine
the content of the compliance HTML comment in draft profiles. Valid values are:
- `"none"` (default): generic notice
- `"fjhsb"`: FJHSB-specific notice
- `"custom"`: user-provided text from `compliance.custom_notice`

If `config.yaml` is missing or `compliance` is not set, default to `"none"`.
For `process --apply`, a missing `config.yaml` still fails with exit 2 before any
drafting (the existing apply-requires-config requirement is unchanged); the
default applies when the config exists without a `compliance` section.

An invalid `framework` value, or `framework: "custom"` with a missing or empty
`custom_notice`, MUST fail config validation (exit 2). `custom_notice` MUST NOT
contain the HTML comment terminator `-->`.

The `--no-compliance` flag MUST suppress the compliance notice entirely.

#### Scenario: a valid draft is written with FJHSB notice and validated frontmatter
- **WHEN** drafting returns valid sections for a resolved, non-existing entity and `compliance.framework` is set to `"fjhsb"` in `config.yaml`
- **THEN** `_meta/queue_drafts/<slug>.md` is written with frontmatter that validates as `PerfilDraft` (`estado: pendiente_revision`, `origen: queue`) and a body containing exactly:
  ```html
  <!--
    BORRADOR GENERADO POR IA PARA EXPLORACIÓN PRELIMINAR.
    Según las Directrices FJHSB: "Los resúmenes generados mediante IA solo
    podrán utilizarse para la exploración bibliográfica preliminar, nunca
    como sustituto de la lectura e interpretación de las fuentes originales."
    Estado: pendiente_revision
  -->
  ```
  and the Referencias placeholder

#### Scenario: a valid draft is written with generic notice when no framework is configured
- **WHEN** drafting returns valid sections for a resolved, non-existing entity and `compliance.framework` is not set or is `"none"`
- **THEN** `_meta/queue_drafts/<slug>.md` is written with frontmatter that validates as `PerfilDraft` and a body containing exactly:
  ```html
  <!--
    Contenido generado por IA para exploración preliminar.
    Verificar contra fuentes originales antes de citar o utilizar.
    Estado: pendiente_revision
  -->
  ```
  and the Referencias placeholder

#### Scenario: --no-compliance suppresses the notice
- **WHEN** `oc queue process --apply --no-compliance` runs
- **THEN** draft profiles are written without any compliance HTML comment

#### Scenario: custom framework uses user-provided notice
- **WHEN** drafting returns valid sections and `compliance.framework` is `"custom"` with `compliance.custom_notice: "Aviso personalizado de la Universidad X"`
- **THEN** `_meta/queue_drafts/<slug>.md` is written with frontmatter that validates as `PerfilDraft` and a body containing the custom HTML comment with the user-provided text

#### Scenario: custom framework without custom_notice fails config validation
- **WHEN** `config.yaml` contains `compliance.framework: "custom"` without `custom_notice` (or with empty string)
- **THEN** `oc queue process --apply` prints a red config validation error and exits 2 before any drafting

#### Scenario: invalid framework value fails config validation
- **WHEN** `config.yaml` contains `compliance.framework: "invalid_value"`
- **THEN** `oc queue process --apply` prints a red config validation error listing valid values and exits 2

### Requirement: AppConfig MUST validate compliance section with Pydantic
The `AppConfig` model in `cli/config.py` MUST gain an optional `compliance`
section modeled as a Pydantic object with:
- `framework`: Literal["none", "fjhsb", "custom"], default "none"
- `custom_notice`: Optional[str], default None

The model MUST use `extra="forbid"` for the compliance section.

Validation rules:
- If `framework` is `"custom"`, `custom_notice` MUST be a non-empty string;
  otherwise config validation fails (exit 2).
- `custom_notice` MUST NOT contain the HTML comment terminator `-->`.
- If `compliance` is not present in `config.yaml`, default to `framework: "none"`.

#### Scenario: valid compliance config is accepted
- **WHEN** `config.yaml` contains `compliance.framework: "fjhsb"`
- **THEN** `AppConfig` loads successfully with `compliance.framework == "fjhsb"`

#### Scenario: missing compliance section defaults to none
- **WHEN** `config.yaml` exists but has no `compliance` section
- **THEN** `AppConfig` loads with `compliance.framework == "none"` (default)

### Requirement: content failures MUST be isolated and infrastructure failures MUST abort
The core MUST handle an unparseable/unrecoverable LLM response or a Pydantic
validation failure for a single item as a non-fatal item error: it MUST save the
raw/invalid payload to `_meta/queue_drafts/errors/<slug>.md` as diagnostic-only
material (never interpreted as a valid profile), MUST mark the item `error` with
a short detail, and MUST continue with remaining pending items.

An LLM infrastructure/transport failure (the call cannot be completed) MUST
abort processing with an execution error (exit 2 at CLI level); the current item
MUST remain `pendiente` and items already transitioned MUST keep their state.

Error diagnostic files MAY be overwritten by a later diagnostic for the same
slug (documented exception: diagnostic, non-authoritative). Draft profile files
MUST NOT be overwritten.

#### Scenario: an unparseable answer becomes a diagnostic error and the batch continues
- **WHEN** the LLM returns an unrecoverable answer for one pending item among several
- **THEN** the item becomes `error` with a diagnostic file under `errors/`, the other pending items are still processed, and the run reports an error outcome

#### Scenario: an infrastructure failure aborts and keeps the current item pending
- **WHEN** the LLM transport fails mid-run
- **THEN** processing aborts with an execution error and the current item remains `pendiente`

### Requirement: queue mutations MUST be idempotent and preserve untouched lines
`process --apply` MUST only change lines for items it actually transitions in
that run and MUST preserve other lines (including comments/blank lines and
non-target items) byte-stable. Re-running `process --apply` MUST be idempotent:
`procesado`, `ya_existe`, `necesita_clarificación`, and `error` items are not
reprocessed (only `pendiente` is). `add` MUST NOT create a duplicate line for a
same-type/same-normalized-entity item that is already `pendiente` or
`necesita_clarificación`.

#### Scenario: a second apply is a no-op
- **WHEN** `process --apply` runs again after all items are in non-pending states
- **THEN** no LLM is called, no files are written, and the queue content remains unchanged

#### Scenario: non-target lines are preserved
- **WHEN** `process --apply` transitions one pending item among several lines
- **THEN** the other lines (including comments and already-processed items) remain byte-identical

### Requirement: queue removals MUST be index-based and preserve untouched lines
Removing items from `_meta/queue.md` MUST be driven by the 1-based index of the
parsed item list (same order and indexing as `oc queue list`: file order,
comments and blank lines excluded). `remove` MUST delete exactly the target
item line. `clear` MUST delete exactly the lines whose state matches the
selected mode (`all` = every state; `processed` = `procesado` and `ya_existe`;
`errors` = `error`). In every case the header, comments, blank lines, and all
non-target item lines MUST be preserved byte-stable, and removal MUST NOT
delete drafts under `_meta/queue_drafts/` or profiles under `_meta/perfiles/`.

#### Scenario: index matches list order
- **WHEN** a queue file with comments, blanks, and items in mixed states is indexed
- **THEN** index 1 is the first parsed item line and indices follow file order, skipping comments and blanks

#### Scenario: removal preserves header and non-target lines
- **WHEN** one item is removed from a file containing the header, comments, and other items
- **THEN** every other line remains byte-identical and no draft or profile file is modified

#### Scenario: clear filters strictly by state
- **WHEN** `clear` runs with mode `processed`
- **THEN** only lines in states `procesado` and `ya_existe` are removed and lines in all other states are preserved byte-stable

