## ADDED Requirements

### Requirement: the CLI MUST expose a deduplicate command
`oc deduplicate` MUST scan every `.md` file in `00_inbox/` and `10_docs/`, read
`hash_cuerpo` from each document's frontmatter and group the files that share
the same non-null hash. Documents without valid frontmatter or without
`hash_cuerpo` MUST be skipped with a yellow warning and MUST NOT abort the
command. For every group of two or more files the command MUST show a Rich
`Panel` with numbered options (`[1]`, `[2]`, ...), each listing the file name,
its `fecha_creacion` date and its `titulo`, and MUST ask `¿Qué archivo
conservar?` with `rich.prompt.Prompt.ask` restricted to the presented numbers;
the chosen file MUST be kept and the other files of the group deleted from
disk. `--remove-oldest` MUST skip the prompt and keep the file with the earliest
`fecha_creacion` (ties broken by file name), deleting the rest. `--dry-run` MUST
show which file would be kept and which deleted and MUST NOT delete anything.
When stdin is not a TTY and `--remove-oldest` is not given, the command MUST
behave as if `--remove-oldest` were given. The command MUST print a final
summary `Eliminados: N archivos · Conservados: M archivos`, where `M` counts the
Markdown files that remain in both directories. It MUST exit 0 when there are
no duplicates or every group was processed, 1 when duplicates were found but
not removed (`--dry-run` or an interrupted selection), and 2 for execution
errors.

#### Scenario: duplicate groups are detected by hash
- **WHEN** three documents exist and two of them share the same `hash_cuerpo`
- **THEN** exactly one duplicate group is reported, containing those two files

#### Scenario: --dry-run deletes nothing
- **WHEN** duplicates exist and `oc deduplicate --dry-run` runs
- **THEN** every file is still on disk, the plan is displayed and the exit code
  is 1

#### Scenario: --remove-oldest keeps the oldest file
- **WHEN** a duplicate group exists and `oc deduplicate --remove-oldest` runs
- **THEN** the file with the earliest `fecha_creacion` is kept, the others are
  deleted and the exit code is 0

#### Scenario: no duplicates exit 0
- **WHEN** every document has a distinct `hash_cuerpo`
- **THEN** the command reports no duplicates and exits 0

#### Scenario: interactive selection keeps the chosen file
- **WHEN** duplicates exist and the user answers the prompt with one of the
  presented numbers
- **THEN** that file is kept, the rest of the group is deleted and the exit code
  is 0

#### Scenario: non-interactive input falls back to --remove-oldest
- **WHEN** stdin is not a TTY and no flag is given
- **THEN** the command keeps the oldest file of each group without prompting

#### Scenario: a document without a hash is skipped
- **WHEN** a Markdown file has no frontmatter or no `hash_cuerpo`
- **THEN** a yellow warning is shown, that file is not grouped and the remaining
  groups are still processed

## MODIFIED Requirements

### Requirement: commands MUST use documented exit codes
Commands MUST use the documented exit codes: 0 for success, 1 when `validate`
finds invalid documents, when a batch ingest finishes with per-file failures or
when `deduplicate` finds duplicates that it did not remove, and 2 for execution
errors (missing files, uninitialized project, provider failures, usage errors).

#### Scenario: validate failure exits 1
- **WHEN** `validate` finds at least one invalid document
- **THEN** the exit code is 1

#### Scenario: batch ingest partial failure exits 1
- **WHEN** a batch ingest processes several files and at least one fails
- **THEN** the exit code is 1

#### Scenario: deduplicate with unremoved duplicates exits 1
- **WHEN** `deduplicate --dry-run` finds duplicate groups
- **THEN** the exit code is 1

#### Scenario: execution error exits 2
- **WHEN** a command fails because of a missing file or a missing project
- **THEN** the exit code is 2
