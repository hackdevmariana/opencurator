## MODIFIED Requirements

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
chosen entity MUST be used as the draft entity. The draft frontmatter MUST
record candidates in `candidatos_propuestos` under this rule:

- If the canonical (normalized, deduplicated) candidate list has MORE THAN ONE
  entry, `candidatos_propuestos` MUST contain ALL of them, including the
  user-chosen candidate when one was selected. No candidate may be dropped at
  any layer between LLM-response parsing and frontmatter serialization.
- Otherwise (zero or one candidate) `candidatos_propuestos` MUST be an empty
  list.

`candidatos_propuestos` applies only when a draft is written (interactive
confirmation or confident resolution). While an item is parked as
`necesita_clarificación` no draft exists; candidate traceability in that state
is the queue line's `candidatos:` metadata, which MUST list every proposed
candidate.

#### Scenario: an ambiguous item is clarified interactively
- **WHEN** resolution returns candidates "Charles Murray" and "Murray Rothbard" in interactive mode and the user chooses "Murray Rothbard"
- **THEN** the user is prompted to choose, the chosen entity is drafted, and the draft frontmatter records both candidates in `candidatos_propuestos`, including the chosen one

#### Scenario: an ambiguous item is parked non-interactively
- **WHEN** resolution is ambiguous and the process runs non-interactively or with `--no-input`
- **THEN** the item is marked `necesita_clarificación` with all candidates listed in the queue line's `candidatos:` metadata, no draft (and therefore no frontmatter) is written, and processing continues

#### Scenario: context disambiguates without prompting
- **WHEN** an item carries context that allows a single confident resolution
- **THEN** the core drafts the resolved entity without prompting and without marking clarification

#### Scenario: a confident multi-candidate resolution is recorded in full
- **WHEN** the LLM resolution is confident but proposes more than one candidate (no prompt is shown)
- **THEN** the draft is written for the resolved entity and `candidatos_propuestos` contains every proposed candidate

#### Scenario: a single-candidate resolution records an empty candidate list
- **WHEN** the LLM resolution proposes zero or one candidate
- **THEN** the draft, if written, validates with `candidatos_propuestos: []`
