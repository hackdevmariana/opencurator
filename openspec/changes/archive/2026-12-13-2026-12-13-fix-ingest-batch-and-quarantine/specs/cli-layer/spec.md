# Spec delta: cli-layer

## MODIFIED Requirements

### Requirement: ingest pdf MUST run the pipeline and save the document to the inbox
The command MUST convert the PDF with `convertir_pdf`, persist the raw text with
`guardar_crudo`, extract metadata with `extraer_metadatos` through the configured
LLM provider, assemble with `ensamblar_documento` passing `procesamiento` and
`generacion`, write `00_inbox/<id>.md` using `to_markdown`, and print a Rich
summary. When the source file stem contains `__` (the `Autor__Titulo.pdf`
convention), the document id MUST be derived from the stem with
`sugerir_id_desde_nombre` from `core/`, taking priority over the id derived from
the LLM-proposed title; otherwise the id MUST come from the proposed title as
today.

#### Scenario: valid PDF produces an inbox document and a raw file
- **WHEN** `ingest pdf` runs on a fixture PDF with a working provider
- **THEN** `00_inbox/<id>.md` exists with valid frontmatter, `raw/<hex>.md`
  exists, and the exit code is 0

#### Scenario: missing file shows a red error without traceback
- **WHEN** `ingest pdf` runs on a nonexistent path
- **THEN** a clear error message is shown, the output has no "Traceback", and the
  exit code is 2

#### Scenario: summary shows identity and integrity data
- **WHEN** `ingest pdf` succeeds
- **THEN** the output contains the document id, the titulo and the hash_cuerpo

#### Scenario: existing document with the same id is overwritten
- **WHEN** `ingest pdf` produces an id that already exists in `00_inbox/`
- **THEN** the file is overwritten and the exit code is 0

#### Scenario: semantic filename preserves the id
- **WHEN** `ingest pdf` converts `Autor__Titulo.pdf` and the LLM proposes a
  different title
- **THEN** the document id is `autor__titulo`, derived from the filename stem
  instead of the proposed title, and the exit code is 0

## ADDED Requirements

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
the next file. When the path does not exist in batch mode, the warning MUST be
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

## REMOVED Requirements

### Requirement: ingest pdf MUST accept a directory for batch ingestion
**Reason**: The command now accepts one or more paths, not just one directory,
and failures are quarantined to `raw/failed/` instead of only being shown as an
error row.

**Migration**: Behaviour is fully covered by "ingest pdf MUST accept multiple
paths and quarantine failed files". The directory expansion, deterministic
order, per-file progress and final table are preserved; a single directory
argument still works and exits 1 when any file fails.
