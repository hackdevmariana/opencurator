## MODIFIED Requirements

### Requirement: the CLI MUST expose a generate command group
The application MUST expose a `generate` command group with `glossary` and
`profile <nombre_entidad>` subcommands. Both MUST validate that the project
exists. `generate glossary` MUST read the Markdown documents in `00_inbox/` and
`10_docs/`, delegate glossary construction to `core.generation` with the
configured LLM, write the result to `_meta/glosario.md` (overwriting it), and
show progress while definitions are generated. Generation logic MUST live in
`core/`; the CLI MUST NOT embed it. `profile` MUST remain a stub that prints an
actionable message describing the artifact it will produce
(`_meta/perfiles/<slug>.md`).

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

#### Scenario: profile stub echoes the entity and slug
- **WHEN** `generate profile "Universidad de Salamanca"` runs in an initialized
  project
- **THEN** the output mentions the entity and its slug and the exit code is 0

#### Scenario: profile requires an entity argument
- **WHEN** `generate profile` runs without an entity name
- **THEN** the usage error is shown and the exit code is 2
