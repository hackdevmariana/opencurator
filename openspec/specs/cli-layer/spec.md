# cli-layer Specification

## Purpose
TBD - created by archiving change add-cli-layer. Update Purpose after archive.
## Requirements
### Requirement: the CLI MUST expose init, ingest and validate as thin commands
The Typer application MUST expose `init`, `ingest pdf`, `ingest url` and
`validate`, delegating conversion, metadata extraction and assembly to
`core.ingestion`; the CLI layer MUST only perform file I/O and console output.

#### Scenario: help lists the commands
- **WHEN** the application runs with `--help`
- **THEN** the output lists `init`, `ingest` and `validate` and the exit code is 0

#### Scenario: ingest exposes pdf and url subcommands
- **WHEN** `ingest --help` runs
- **THEN** the output lists the `pdf` and `url` subcommands and the exit code is 0

### Requirement: init MUST create the project structure and config.yaml
The command MUST create `00_inbox/`, `10_docs/`, `raw/` and `_meta/` plus a basic
`config.yaml` under the target route (default `.`), and MUST refuse to overwrite
an existing `config.yaml`.

#### Scenario: empty directory is initialized
- **WHEN** `init` runs in an empty directory
- **THEN** the four folders and `config.yaml` exist and the exit code is 0

#### Scenario: existing config.yaml is not overwritten
- **WHEN** `init` runs where `config.yaml` already exists
- **THEN** a red error is shown, `config.yaml` is unchanged and the exit code is 2

### Requirement: ingest pdf MUST run the pipeline and save the document to the inbox
The command MUST convert the PDF with `convertir_pdf`, persist the raw text with
`guardar_crudo`, extract metadata with `extraer_metadatos` through the configured
LLM provider, assemble with `ensamblar_documento` passing `procesamiento` and
`generacion`, write `00_inbox/<id>.md` using `to_markdown`, and print a Rich
summary.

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

### Requirement: ingest url MUST run the same pipeline from convertir_url
The command MUST follow the same pipeline using `convertir_url`; download or
extraction failures MUST surface as red messages.

#### Scenario: successful extraction produces an inbox document
- **WHEN** `ingest url` runs and the extractor returns content
- **THEN** `00_inbox/<id>.md` exists and the exit code is 0

#### Scenario: download failure shows a red error without traceback
- **WHEN** the download fails
- **THEN** a clear error is shown, the output has no "Traceback", and the exit
  code is 2

### Requirement: validate MUST check every Markdown file in inbox and docs
The command MUST read each `*.md` in `00_inbox/` and `10_docs/`, parse each file
with `DocumentoMetadata.desde_markdown`, print a Rich table with per-file status
and errors plus totals, and MUST NOT embed parsing logic itself.

#### Scenario: all files valid are reported with totals
- **WHEN** both folders contain only valid documents
- **THEN** the table lists them as valid, totals show the valid count and the
  exit code is 0

#### Scenario: invalid file shows its specific error
- **WHEN** one file has an unknown frontmatter field
- **THEN** its row shows the filename and the specific error, totals count it as
  invalid, and the exit code is 1

#### Scenario: uninitialized project shows a red error
- **WHEN** neither `00_inbox/` nor `10_docs/` exists
- **THEN** a red error tells the user to run `init` and the exit code is 2

### Requirement: the CLI MUST render core exceptions as red messages without tracebacks
`FileNotFoundError`, `ValidationError`, `ValueError` and provider errors MUST be
caught and displayed as clear red terminal messages; Python tracebacks MUST NOT
appear in the output.

#### Scenario: core exception is rendered as a message
- **WHEN** a core function raises during a command
- **THEN** the output contains the error text and does not contain "Traceback"

### Requirement: commands MUST use documented exit codes
Commands MUST use the documented exit codes: 0 for success, 1 when `validate`
finds invalid documents, and 2 for execution errors (missing files,
uninitialized project, provider failures, usage errors).

#### Scenario: validate failure exits 1
- **WHEN** `validate` finds at least one invalid document
- **THEN** the exit code is 1

#### Scenario: execution error exits 2
- **WHEN** a command fails because of a missing file or a missing project
- **THEN** the exit code is 2

