# Spec delta: cli-layer

## ADDED Requirements

### Requirement: the CLI MUST expose a merge-profiles command
`oc merge-profiles [--apply]` MUST scan `_meta/perfiles/*.md` in deterministic
order, detect groups of duplicated author profiles (two profiles are duplicates
when the normalized entity of one equals the normalized entity or any
normalized variant of the other, in both directions, using the shared
`normalizar_autor` normalization) and, in its default mode, MUST NOT modify any
file: it MUST render a Rich table with the columns `Perfil A`, `Perfil B` and
`Acción`, where every row proposes keeping the primary profile and deleting one
secondary, and it MUST exit 1 when merges are proposed and not applied. The
primary profile of a group MUST be the file with the longest slug (the most
specific one), ties broken by the largest body content. With `--apply` the
command MUST write the merged profile (primary body preserved, union of the
frontmatter `variantes` and `obras` lists, combined `Referencias`), delete every
secondary file, print `Fusiones aplicadas: N · Archivos eliminados: M` and exit
0. A profile whose frontmatter cannot be parsed or whose `entidad` is empty MUST
be skipped with a yellow warning without aborting the command. When `_meta/`
does not exist the command MUST fail with a red error suggesting `oc init` and
exit 2; when `_meta/perfiles` contains no `*.md` files it MUST report a yellow
message and exit 0. The command MUST NOT read `config.yaml` nor use an LLM.

#### Scenario: the default mode proposes merges without touching files
- **WHEN** `oc merge-profiles` runs on a project with duplicate profiles
- **THEN** the table lists the proposed merges and every profile file is still
  on disk, and the exit code is 1

#### Scenario: duplicates are found through declared variants
- **WHEN** `_meta/perfiles/` holds `mises.md` (entity `Mises`) and
  `ludwig-von-mises.md` (entity `Ludwig von Mises`, variant `Mises`)
- **THEN** exactly one merge group is proposed for both profiles

#### Scenario: --apply merges and deletes the secondary
- **WHEN** `oc merge-profiles --apply` runs on a duplicate group
- **THEN** the primary file is rewritten with the merged content, the secondary
  file is deleted, the summary `Fusiones aplicadas: 1 · Archivos eliminados: 1`
  is printed and the exit code is 0

#### Scenario: the primary is the longest slug
- **WHEN** a group contains `mises.md` and `ludwig-von-mises.md`
- **THEN** the primary is `ludwig-von-mises.md` and the secondary
  `mises.md` is the one deleted

#### Scenario: no duplicates exit 0
- **WHEN** every profile has a distinct normalized entity and no matching
  variants
- **THEN** the command reports that there are no duplicates and exits 0

#### Scenario: a malformed profile is skipped
- **WHEN** one profile has broken frontmatter or an empty `entidad`
- **THEN** a yellow warning names the file, the remaining profiles are still
  analyzed and the command does not abort

#### Scenario: a missing project is an execution error
- **WHEN** `_meta/` does not exist
- **THEN** a red error suggesting `oc init` is shown and the exit code is 2

#### Scenario: an empty profiles directory exits 0
- **WHEN** `_meta/perfiles/` exists but contains no `*.md` files
- **THEN** a yellow message is shown and the exit code is 0

#### Scenario: a group of three merges into one primary
- **WHEN** three profiles belong to the same connected group
- **THEN** the table shows the primary with the two secondaries and `--apply`
  leaves a single merged file

#### Scenario: a merge does not need config.yaml
- **WHEN** `oc merge-profiles` runs in a project without `config.yaml`
- **THEN** it detects and merges profiles normally
