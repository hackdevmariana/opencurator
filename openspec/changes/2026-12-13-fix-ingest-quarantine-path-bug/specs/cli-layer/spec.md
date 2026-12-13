# Spec delta: cli-layer

## MODIFIED Requirements

### Requirement: ingest pdf MUST accept multiple paths and quarantine failed files
`ingest pdf` MUST accept one or more paths (`rutas`). Each path that is a
directory MUST be expanded to its `*.pdf` files in deterministic order; each
path that is a file MUST be processed as given. When exactly one file path is
given, the command MUST keep the single-file behaviour (panel summary with ID,
title and hash). In batch mode every file MUST be processed independently: a
failure during conversion or metadata extraction MUST print a yellow warning
`⚠️ Falló <nombre>: <mensaje>`, MUST move the original file to
`raw/failed/<nombre>` (creating the directory if needed, adding a numeric suffix
on collision so no previously quarantined file is lost) and MUST continue with
the next file. The `<mensaje>` MUST be the underlying conversion or metadata
error raised by `core/ingestion` (for example a `ValueError` describing the
failed PDF); the command MUST NOT surface an internal implementation error such
as an `AttributeError`, and every path used for naming or moving MUST be handled
as a `Path`. When the path does not exist in batch mode, the warning MUST be
shown without attempting to move it. At the end, if any file was quarantined,
the command MUST report `N archivos movidos a raw/failed/ para revisión
manual.` in yellow. The exit code MUST be 1 when any file failed and 0 when
every file succeeds. The command MUST NOT abort the batch on a single failure.

#### Scenario: multiple paths ingest every PDF
- **WHEN** `ingest pdf` runs with two file paths and a working provider
- **THEN** two documents are written to `00_inbox/`, the final table lists both
  IDs and titles, and the exit code is 0

#### Scenario: a failing file is quarantined and the batch continues
- **WHEN** one file in a batch fails during conversion or metadata extraction
- **THEN** a yellow warning names the file and its error, the original file is
  moved to `raw/failed/<nombre>`, the other files are still ingested, and the
  exit code is 1

#### Scenario: the warning shows the real conversion error
- **WHEN** one file in a batch fails because `convertir_pdf` raises a
  `ValueError` describing the PDF
- **THEN** the yellow warning contains that `ValueError` message (never
  `'str' object has no attribute 'name'`), the file is moved to
  `raw/failed/<nombre>`, the other files are ingested, and the exit code is 1

#### Scenario: quarantine is reported in the summary
- **WHEN** two files in a batch fail and are quarantined
- **THEN** the output contains `2 archivos movidos a raw/failed/ para revisión
  manual.` and the exit code is 1

#### Scenario: an existing quarantined file is not overwritten
- **WHEN** `raw/failed/` already contains a file with the failing file's name
- **THEN** the new original is moved with a numeric suffix and the previous file
  is kept

#### Scenario: single-file behaviour is preserved
- **WHEN** `ingest pdf` receives exactly one path that is not a directory
- **THEN** it behaves exactly as before (panel summary with ID, title and hash)
  and a failure is still a red error with exit code 2 without moving the file

#### Scenario: empty expansion is an execution error
- **WHEN** every given path is a directory without `*.pdf` files
- **THEN** a clear error message is shown and the exit code is 2
