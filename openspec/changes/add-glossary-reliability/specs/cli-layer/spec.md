## ADDED Requirements

### Requirement: glossary retry MUST regenerate only failed terms
`generate glossary` MUST accept a `--retry-failed` option. With it, the command
MUST read the existing `_meta/glosario.md`, keep every definition that is not the
`_(definición no disponible)_` placeholder, and regenerate only the terms whose
definition is the placeholder or that do not appear in the file yet, calling the
LLM exclusively for those terms. Parsing MUST derive each term's key with the
slug function and MUST ignore the `*(también aparece como: …)*` line and the
single-document marker so they are not duplicated on re-render. The command MUST
rewrite the whole glossary, preserving the valid definitions. It MUST exit 2 with
a clear error when the glossary file does not exist, exit 0 when no term needs
regeneration, and exit 1 when failures remain.

#### Scenario: only placeholders are regenerated
- **WHEN** the existing glossary has three placeholder terms and other valid
  definitions, and `--retry-failed` runs
- **THEN** exactly three LLM calls are made, the valid definitions are preserved,
  and the exit code is 0

#### Scenario: retry without an existing glossary fails clearly
- **WHEN** `--retry-failed` runs and `_meta/glosario.md` does not exist
- **THEN** a red error tells the user to generate the glossary first and the
  exit code is 2

#### Scenario: retry with nothing to do
- **WHEN** every term in the existing glossary already has a valid definition
- **THEN** no LLM call is made, a message reports there are no failed terms, and
  the exit code is 0
