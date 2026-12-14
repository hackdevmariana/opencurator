# Spec delta: cli-layer

## ADDED Requirements

### Requirement: the CLI MUST expose an enrich-profiles command
`oc enrich-profiles [--apply]` MUST scan `_meta/perfiles/*.md` in deterministic
order and, for every profile, count the mentions of its `entidad` and declared
`variantes` across every `*.md` document under `00_inbox/` and `10_docs/` using
the shared corpus helpers, then rebuild the profile `## Referencias` section
from those counts. A document with at least one mention MUST get a reference; an
existing reference MUST NOT be duplicated and its counter MUST be refreshed; the
section MUST be ordered by mention count descending. In its default mode the
command MUST NOT modify any file: it MUST print one yellow line per profile with
pending changes — `Perfil <entidad>: se añadirían Y referencias` (singular
`se añadiría 1 referencia`) and/or `Perfil <entidad>: se actualizarían Z
referencias existentes` (singular `se actualizaría 1 referencia existente`) —
then the hint `Para aplicar: oc enrich-profiles --apply`, and MUST exit 1. When
nothing changes it MUST print a yellow `No hay referencias por añadir o
actualizar.` and exit 0. With `--apply` it MUST write only the profiles whose
content changes, print a green `✓ Perfil <entidad>: Y añadidas · Z
actualizadas` per changed profile and the summary `Referencias actualizadas: N
perfiles · X añadidas · Z actualizadas`, and exit 0; running it again MUST exit
0 without writing. A profile whose frontmatter cannot be parsed or whose
`entidad` is empty MUST be skipped with a yellow `⚠️` warning without aborting
the command, and a document without valid frontmatter MUST be skipped with a
yellow `Omitido:` warning. When `_meta/` does not exist the command MUST fail
with a red error suggesting `oc init` and exit 2; when `_meta/perfiles` contains
no `*.md` files it MUST report a yellow message and exit 0. The command MUST NOT
read `config.yaml` nor use an LLM.

#### Scenario: the default mode reports without writing
- **WHEN** `oc enrich-profiles` runs on a project whose profiles miss references
- **THEN** a yellow line per affected profile and the `--apply` hint are printed,
  every profile file is unchanged and the exit code is 1

#### Scenario: --apply writes the references
- **WHEN** `oc enrich-profiles --apply` runs on a profile that misses a mention
- **THEN** the profile gains the reference line, the green summary
  `Referencias actualizadas: 1 perfiles · 1 añadidas · 0 actualizadas` is
  printed and the exit code is 0

#### Scenario: variants are counted
- **WHEN** a profile declares the variant `Mises` and a document only mentions
  `Mises`
- **THEN** that document is added as a reference of the profile

#### Scenario: an existing reference is refreshed without duplication
- **WHEN** the profile already links a document with `· 9 menciones` and the
  recount finds 2
- **THEN** the section keeps a single line for that document with `· 2
  menciones`

#### Scenario: nothing to change exits 0
- **WHEN** every reference of every profile is already up to date
- **THEN** a yellow `No hay referencias por añadir o actualizar.` is printed and
  the exit code is 0

#### Scenario: a missing project is an execution error
- **WHEN** `_meta/` does not exist
- **THEN** a red error suggesting `oc init` is shown and the exit code is 2

#### Scenario: an empty profiles directory exits 0
- **WHEN** `_meta/perfiles/` exists but contains no `*.md` files
- **THEN** a yellow message is shown and the exit code is 0

#### Scenario: a malformed profile is skipped
- **WHEN** one profile has broken frontmatter or an empty `entidad`
- **THEN** a yellow warning names the file, the remaining profiles are still
  enriched and the command does not abort

#### Scenario: a document without frontmatter is skipped
- **WHEN** a `00_inbox/` or `10_docs/` file has no valid frontmatter
- **THEN** an `Omitido:` warning is printed and the file is not counted

#### Scenario: the command runs without config.yaml
- **WHEN** `oc enrich-profiles` runs in a project without `config.yaml`
- **THEN** it counts and updates references normally, with no LLM call
