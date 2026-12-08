## MODIFIED Requirements

### Requirement: the CLI MUST expose a generate command group
The application MUST expose a `generate` command group with `glossary` and
`profile <nombre_entidad>` subcommands. Both MUST validate that the project
exists. `generate glossary` MUST read the Markdown documents in `00_inbox/` and
`10_docs/`, delegate glossary construction to `core.generation` with the
configured LLM, write the result to `_meta/glosario.md` (overwriting it), and
show progress while definitions are generated. `generate profile` MUST search
the entity's mentions in the same documents, delegate profile construction to
`core.generation`, write the result to `_meta/perfiles/<slug>.md` (overwriting
it) and show progress while its sections are generated. Before touching the
filesystem for project discovery, LLM setup or artifact creation, `generate
profile` MUST compute the target slug and MUST reject an entity whose slug is
empty or contains no alphanumeric character with a red error stating that the
entity name is not valid and exit code 2, without writing an artifact.
`generate profile` MUST accept a `--quick` flag that requests a single LLM call
for all three sections, intended for entities with 1-2 mentions. When no
document mentions the entity, `generate profile` MUST fail with a clear,
actionable error and exit code 2 without writing an artifact. Generation logic
MUST live in `core/`; the CLI MUST NOT embed it.

#### Scenario: generate is listed in help
- **WHEN** the application runs with `--help`
- **THEN** `generate` appears as a command group and the exit code is 0

#### Scenario: glossary requires an initialized project
- **WHEN** `generate glossary` runs without `00_inbox/` or `10_docs/`
- **THEN** a red error tells the user to run `init` and the exit code is 2

#### Scenario: glossary writes the artifact
- **WHEN** `generate glossary` runs in an initialized project with documents
- **THEN** `_meta/glosario.md` is written, a summary reports the number of terms
  and documents, and the exit code is 0

#### Scenario: glossary continues when a definition fails
- **WHEN** the LLM fails for one term while generating the glossary
- **THEN** `_meta/glosario.md` is still written with a placeholder for that term,
  the failure is reported, and the exit code is 1

#### Scenario: profile rejects an invalid entity name
- **WHEN** `generate profile "."` runs
- **THEN** a red error states that the entity name is not valid, no file is
  created under `_meta/perfiles/`, and the exit code is 2

#### Scenario: profile writes the artifact
- **WHEN** `generate profile "Ludwig von Mises"` runs in an initialized project
  where the entity appears in documents
- **THEN** `_meta/perfiles/ludwig-von-mises.md` is written, a summary reports the
  number of mentions and documents, and the exit code is 0

#### Scenario: profile quick mode uses one LLM call
- **WHEN** `generate profile "Ludwig von Mises" --quick` runs with matching
  documents
- **THEN** exactly one LLM call is made, the artifact is written and the exit
  code is 0

#### Scenario: profile fails clearly when the entity is absent
- **WHEN** `generate profile "Entidad Inexistente"` runs and no document
  mentions it
- **THEN** a red error names the entity and suggests checking the spelling or
  ingesting more documents, and the exit code is 2

#### Scenario: profile continues when a section fails
- **WHEN** the LLM fails for one profile section
- **THEN** the profile is still written with a placeholder for that section, the
  failure is reported, and the exit code is 1

#### Scenario: profile requires an entity argument
- **WHEN** `generate profile` runs without an entity name
- **THEN** the usage error is shown and the exit code is 2
