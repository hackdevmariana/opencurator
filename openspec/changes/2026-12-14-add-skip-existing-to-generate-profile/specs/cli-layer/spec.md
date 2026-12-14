# Spec delta: cli-layer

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
for all three sections, intended for entities with 1-2 mentions. `generate
profile` MUST accept an optional `--variantes <lista>` flag holding alternative
spellings of the entity name separated by commas, and an optional
`--auto-variantes` flag that derives common mutations of the entity name with
`generar_variantes_automaticas` from `core/`. When either flag is given the CLI
MUST compute the new variants in `core/` and pass them to the renderer, which
merges them with the variants already declared in an existing profile
(case-insensitive duplicates removed, existing entries win). When neither flag
is given the profile MUST NOT gain a `variantes` field beyond the preservation
that regeneration already performs. Both flags MAY be combined; the CLI MUST
NOT embed the generation or merge logic. `generate profile` MUST accept a
`--force` flag (alias `--standalone`) that creates the profile without
searching for mentions: when given, the command MUST skip the document search,
MUST NOT call the LLM or require `config.yaml`, MUST write
`_meta/perfiles/<slug>.md` with the agreed profile format skeleton (frontmatter
with `entidad`, `generado` and empty `obras`, the four standard sections with
the `_(no disponible)_` placeholder and no reference entries) and MUST report
`Perfil creado en modo standalone (sin documentos ingeridos)` in the summary
instead of the mention count. Project initialization MUST still be required:
without `00_inbox/` or `10_docs/` the command fails with exit 2 suggesting `oc
init`, and an invalid slug MUST still fail with exit 2 without writing an
artifact. `--force` MUST combine with `--variantes` and `--auto-variantes`,
MUST take precedence when mentions exist, and `--quick` MUST have no effect
with it. When no document mentions the entity, `generate profile` MUST fail
with a clear, actionable error and exit code 2 without writing an artifact
unless `--force` is given.
`generate profile` MUST accept a `--skip-existing` flag (alias `--if-missing`)
implementing an ensure-exists operation. When `_meta/perfiles/<slug>.md` does
not exist, the command MUST create the standalone skeleton exactly as `--force`
does — no document search, no LLM call, no `config.yaml` required — applying
`--variantes` and `--auto-variantes` when given. When the profile already
exists, the command MUST NOT write anything, MUST NOT add or merge `variantes`
(manual curation is respected), MUST print a yellow warning
`Perfil <entidad>: ya existe, omitido.` and MUST exit 0 without the creation
summary. `--skip-existing` MUST take precedence over `--force`: when both flags
are given and the profile exists, the command MUST skip. `--skip-existing` MUST
NOT relax any precondition: the slug MUST still be validated before touching
the filesystem (exit 2 when invalid) and the project MUST still be initialized
(exit 2 suggesting `oc init`). Exit codes are 0 when the profile is created or
skipped and 2 when the slug is invalid or the project is not initialized; the
exit code 1 for failed sections does not apply because no LLM is called.
Generation logic MUST live in `core/`; the CLI MUST
NOT embed it.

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

#### Scenario: profile stores manual variantes
- **WHEN** `generate profile "Joseph Alois Schumpeter" --variantes "Joseph A. Schumpeter,Schumpeter"` runs with matching documents
- **THEN** the frontmatter of the written profile declares `variantes` with
  `Joseph A. Schumpeter` and `Schumpeter`, and the exit code is 0

#### Scenario: profile generates automatic variantes
- **WHEN** `generate profile "Joseph Alois Schumpeter" --auto-variantes` runs
  with matching documents
- **THEN** the frontmatter `variantes` include `Joseph A. Schumpeter`,
  `Joseph Schumpeter`, `Schumpeter`, `joseph alois schumpeter`,
  `JOSEPH ALOIS SCHUMPETER` and `joseph a. schumpeter`, with no exact
  duplicates, sorted alphabetically, and the exit code is 0

#### Scenario: profile combines both variantes flags
- **WHEN** `generate profile "Joseph Alois Schumpeter" --auto-variantes --variantes "Prof. Schumpeter"` runs with matching documents
- **THEN** the frontmatter `variantes` include every automatic variant plus
  `Prof. Schumpeter`, and the exit code is 0

#### Scenario: profile without variantes flags declares no variantes
- **WHEN** `generate profile "Joseph Alois Schumpeter"` runs with matching
  documents and no profile exists yet
- **THEN** the written frontmatter has no `variantes` key and the exit code is 0

#### Scenario: force creates the profile without documents
- **WHEN** `generate profile "Joseph Alois Schumpeter" --force` runs in an
  initialized project where no document mentions the entity
- **THEN** `_meta/perfiles/joseph-alois-schumpeter.md` is written with the
  profile format skeleton and empty works, the summary contains
  `Perfil creado en modo standalone (sin documentos ingeridos)` and the exit
  code is 0

#### Scenario: force requires an initialized project
- **WHEN** `generate profile "Mises" --force` runs without `00_inbox/` or
  `10_docs/`
- **THEN** a red error suggests running `oc init` and the exit code is 2

#### Scenario: force does not require config
- **WHEN** `generate profile "Mises" --force` runs in an initialized project
  without `config.yaml`
- **THEN** the profile is written and the exit code is 0

#### Scenario: force combines with auto variantes
- **WHEN** `generate profile "Joseph Alois Schumpeter" --force --auto-variantes`
  runs
- **THEN** the frontmatter declares the automatic `variantes` and the exit code
  is 0

#### Scenario: force does not bypass slug validation
- **WHEN** `generate profile "." --force` runs
- **THEN** a red error states that the entity name is not valid, no file is
  created under `_meta/perfiles/`, and the exit code is 2

#### Scenario: profile fails clearly when the entity is absent
- **WHEN** `generate profile "Entidad Inexistente"` runs and no document
  mentions it
- **THEN** a red error names the entity and suggests checking the spelling or
  ingesting more documents, and the exit code is 2

#### Scenario: skip-existing creates the profile when missing
- **WHEN** `generate profile "Joseph Alois Schumpeter" --skip-existing` runs
  in an initialized project where no document mentions the entity and no
  profile exists yet
- **THEN** `_meta/perfiles/joseph-alois-schumpeter.md` is written with the
  profile format skeleton, the summary contains
  `Perfil creado en modo standalone (sin documentos ingeridos)`, and the exit
  code is 0

#### Scenario: skip-existing skips an existing profile
- **WHEN** `generate profile "Ludwig von Mises" --skip-existing` runs and
  `_meta/perfiles/ludwig-von-mises.md` already exists
- **THEN** no file is written, a yellow warning states
  `Perfil Ludwig von Mises: ya existe, omitido.`, no creation summary is
  printed, and the exit code is 0

#### Scenario: skip-existing does not touch variantes of an existing profile
- **WHEN** `generate profile "Ludwig von Mises" --skip-existing
  --auto-variantes` runs and the profile already exists
- **THEN** the profile file is left byte for byte unchanged (no `variantes` are
  added or merged), the warning is printed, and the exit code is 0

#### Scenario: skip-existing wins over force
- **WHEN** `generate profile "Ludwig von Mises" --skip-existing --force` runs
  and the profile already exists
- **THEN** the profile is skipped with no write, the warning is printed, and
  the exit code is 0

#### Scenario: skip-existing requires an initialized project
- **WHEN** `generate profile "Mises" --skip-existing` runs without
  `00_inbox/` or `10_docs/`
- **THEN** a red error suggests running `oc init` and the exit code is 2

#### Scenario: skip-existing does not bypass slug validation
- **WHEN** `generate profile "." --skip-existing` runs
- **THEN** a red error states that the entity name is not valid, no file is
  created under `_meta/perfiles/`, and the exit code is 2

#### Scenario: skip-existing does not require config
- **WHEN** `generate profile "Joseph Alois Schumpeter" --skip-existing` runs
  in an initialized project without `config.yaml` and no profile exists yet
- **THEN** the profile is written in standalone mode and the exit code is 0
