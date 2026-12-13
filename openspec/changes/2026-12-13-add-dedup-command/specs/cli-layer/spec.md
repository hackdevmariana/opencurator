# Spec delta: cli-layer

## ADDED Requirements

### Requirement: the CLI MUST expose a dedup command
`oc dedup <directorio>` MUST accept a directory, an optional
`--threshold <porcentaje>` (default 85, valid range (0, 100]) and an optional
`--delete`. It MUST detect PDFs whose extracted-text similarity is at or above
the threshold, using SHA-256 byte-identity as a fast path (reported at 100%
without extracting text) and `difflib.SequenceMatcher` with `autojunk=False`
otherwise. The command MUST NOT require an initialized project nor
`config.yaml`, and MUST NOT delete or modify any file in its default mode. In
the default mode it MUST render a Rich table with the columns `Grupo`,
`Archivo 1`, `Archivo 2`, `Similitud` and `Acción recomendada`, and MUST exit 1
when duplicates are found and not removed. With `--delete` it MUST delete every
file in each group except the kept one, where the kept file is the one whose
stem follows the `Autor__Titulo.pdf` convention when exactly one does, and the
alphabetically first otherwise; it MUST print the summary `Eliminados: N
archivos · Conservados: M archivos` and exit 0. PDFs that cannot be read MUST
be skipped with a yellow warning and MUST NOT abort the command. A path that
does not exist or is not a directory, and an out-of-range threshold, MUST fail
with a red error and exit 2. A directory without `*.pdf` files MUST report a
yellow message and exit 0, and no duplicates MUST report a yellow message and
exit 0.

#### Scenario: similar PDFs are reported in the default mode
- **WHEN** a directory holds two PDFs whose extracted texts are at least 85%
  similar and `oc dedup <directorio>` runs
- **THEN** the table shows one group with both file names, their similarity and
  a recommended action, no file is deleted, and the exit code is 1

#### Scenario: no duplicates exit 0
- **WHEN** every PDF in the directory is dissimilar to the others
- **THEN** the command reports that there are no duplicates and exits 0

#### Scenario: --delete keeps the cleanest name
- **WHEN** `oc dedup <directorio> --delete` runs on a group with
  `PracticalAnarchy.pdf` and `Anarquia_Cotidiana.pdf`
- **THEN** `Anarquia_Cotidiana.pdf` is kept, `PracticalAnarchy.pdf` is deleted,
  the summary `Eliminados: 1 archivos · Conservados: 1 archivos` is printed and
  the exit code is 0

#### Scenario: identical bytes are detected by hash
- **WHEN** two files in the directory are byte-for-byte identical
- **THEN** they are reported as a group with 100% similarity without extracting
  their text

#### Scenario: the threshold is respected
- **WHEN** two PDFs are about 70% similar and the command runs with the default
  85% threshold
- **THEN** they do not appear as duplicates

#### Scenario: a missing directory is an execution error
- **WHEN** the given path does not exist
- **THEN** a red error is shown and the exit code is 2

#### Scenario: a non-directory path is an execution error
- **WHEN** the given path points to a file
- **THEN** a red error is shown and the exit code is 2

#### Scenario: a directory without PDFs exits 0
- **WHEN** the directory contains no `*.pdf` files
- **THEN** a yellow message is shown and the exit code is 0

#### Scenario: an unreadable PDF is skipped
- **WHEN** one PDF cannot be read and another one is readable
- **THEN** a yellow warning names the unreadable file, the readable file is
  still compared, and the command does not abort

#### Scenario: an invalid threshold is an execution error
- **WHEN** `--threshold 0` or `--threshold 150` is given
- **THEN** a red error is shown and the exit code is 2

#### Scenario: the command runs without a project
- **WHEN** `oc dedup <directorio>` runs outside an initialized project without
  `config.yaml`
- **THEN** the command detects duplicates normally
