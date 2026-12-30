## ADDED Requirements

### Requirement: the CLI MUST expose a scan command
`oc scan <path>` MUST analyze a single `.md` file or a directory for
`[[...]]` and `$...$` markers and MUST print a Rich table with the counters
`Enlaces`, `Únicas`, `Ya curadas`, `Ya en cola` and `Nuevas`. `scan` MUST
NOT read `config.yaml` and MUST NOT call an LLM. `--tipo` MUST default to
`autor` and MUST be validated against the queue types before any file is
read. By default `scan` MUST be a dry-run that writes nothing: when new
entities exist it MUST list them and print a yellow
`Para aplicar: oc scan <path> --apply` hint and exit 1; with nothing new it
MUST print a yellow `Aviso: sin cambios` and exit 0. With `--apply` each
new entity MUST be appended as a `pendiente` item through `añadir_item`,
preserving `_meta/queue.md` byte for byte, and the command MUST print a
green count of appended items. An uninitialized project, a missing path, a
path that is not a `.md` file, an invalid `--tipo` or a malformed queue
file MUST exit 2 with a red `Error: ...`. Unreadable files MUST be skipped
with a yellow warning without aborting the batch.

#### Scenario: dry-run reports counters and writes nothing
- **WHEN** `oc scan notas/` finds three new entities and no profile or queue match
- **THEN** the table shows `Enlaces 3`, `Únicas 3`, `Ya curadas 0`, `Ya en cola 0`, `Nuevas 3`, the file `_meta/queue.md` is untouched, the yellow `Para aplicar: oc scan notas/ --apply` hint is printed and the exit code is 1

#### Scenario: apply appends only the missing entities
- **WHEN** `oc scan notas/ --apply` runs where one entity has a profile and another is already queued as `pendiente`
- **THEN** only the remaining entity is appended as `- [ ] [autor] ...`, a green count is printed and the exit code is 0

#### Scenario: a second scan is idempotent
- **WHEN** `oc scan . --apply` is run twice over the same notes
- **THEN** the first run appends the entities and the second reports `Nuevas 0` with a yellow `Aviso: sin cambios` and exit 0, without duplicating lines

#### Scenario: scan works without config.yaml
- **WHEN** `config.yaml` does not exist and `oc scan notas/ --apply` runs
- **THEN** the command completes normally without mentioning configuration

#### Scenario: an invalid type exits 2 before scanning
- **WHEN** the user runs `oc scan notas/ --tipo foo`
- **THEN** a red error listing `autor`, `obra` and `concepto` is printed and the exit code is 2, with no file read

#### Scenario: an uninitialized project exits 2
- **WHEN** `_meta/` is missing and the user runs `oc scan .`
- **THEN** a red error suggesting `oc init` is printed and the exit code is 2

#### Scenario: unreadable files do not abort the batch
- **WHEN** one file in the directory cannot be read while others can
- **THEN** a yellow warning names the file, the remaining files are still scanned, and the batch finishes with exit code 1

#### Scenario: no links exits zero with a yellow message
- **WHEN** the scanned files contain no valid markers
- **THEN** the table shows zero counters, a yellow `No se detectaron enlaces` is printed and the exit code is 0
