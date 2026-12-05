## ADDED Requirements

### Requirement: ingest pdf MUST accept a directory for batch ingestion
When the argument is a directory, `ingest pdf` MUST process every `*.pdf` in it
in deterministic order, print progress per file, and finish with a Rich table
listing, for each file, its ID, title and status. A directory without PDFs MUST
be reported as an execution error (exit 2). A failure on one file MUST NOT abort
the batch: it MUST be shown as an error row and the remaining files MUST still be
processed.

#### Scenario: directory with two PDFs produces two documents
- **WHEN** `ingest pdf` runs on a directory containing two PDFs with a working
  provider
- **THEN** two documents are written to `00_inbox/`, the final table lists both
  IDs and titles, and the exit code is 0

#### Scenario: empty directory is an execution error
- **WHEN** `ingest pdf` runs on a directory without `*.pdf` files
- **THEN** a clear error message is shown and the exit code is 2

#### Scenario: one failing file does not abort the batch
- **WHEN** one file in the directory fails during conversion or metadata
  extraction
- **THEN** its row shows an error, the other files are still ingested, and the
  exit code is 1

#### Scenario: single-file behaviour is preserved
- **WHEN** `ingest pdf` receives a path that is not a directory
- **THEN** it behaves exactly as before (panel summary with ID, title and hash)

### Requirement: ingest url MUST accept a .txt file with a URL list
When the argument is not a URL and ends in `.txt`, `ingest url` MUST read one URL
per line, ignoring blank lines and lines starting with `#`, and ingest every URL
following the same pipeline and exit-code rules as the PDF batch. A directory
argument MUST be rejected with a message telling the user to pass a `.txt` file.

#### Scenario: a .txt file with two URLs ingests both
- **WHEN** `ingest url` runs on a `.txt` file containing two valid URLs and
  extraction succeeds
- **THEN** two documents are written to `00_inbox/`, the final table lists both,
  and the exit code is 0

#### Scenario: blank lines and comments are ignored
- **WHEN** the `.txt` file contains empty lines or `#` comments between URLs
- **THEN** those lines are not processed and the exit code is 0 when the URLs
  succeed

#### Scenario: directory argument is rejected
- **WHEN** `ingest url` receives a directory
- **THEN** a clear error explains that a `.txt` file with URLs must be used and
  the exit code is 2

### Requirement: the CLI MUST expose a generate command group
The application MUST expose a `generate` command group with `glossary` and
`profile <nombre_entidad>` subcommands. Both MUST validate that the project
exists and print an actionable message describing the artifact they will produce
(`_meta/glosario.md` and `_meta/perfiles/<slug>.md` respectively). Generation
logic MUST live in `core/` in a future change; the CLI MUST NOT embed it.

#### Scenario: generate is listed in help
- **WHEN** the application runs with `--help`
- **THEN** `generate` appears as a command group and the exit code is 0

#### Scenario: glossary requires an initialized project
- **WHEN** `generate glossary` runs without `00_inbox/` or `10_docs/`
- **THEN** a red error tells the user to run `init` and the exit code is 2

#### Scenario: glossary stub describes its artifact
- **WHEN** `generate glossary` runs in an initialized project
- **THEN** the output mentions `_meta/glosario.md` and the number of documents it
  will consider, and the exit code is 0

#### Scenario: profile stub echoes the entity and slug
- **WHEN** `generate profile "Universidad de Salamanca"` runs in an initialized
  project
- **THEN** the output mentions the entity and its slug and the exit code is 0

#### Scenario: profile requires an entity argument
- **WHEN** `generate profile` runs without an entity name
- **THEN** the usage error is shown and the exit code is 2

### Requirement: CLI output MUST NOT leak third-party dependency warnings
Running any command MUST NOT print warnings such as the urllib3
`DependencyWarning` about missing SOCKS support; these MUST be filtered before
importing the ingestion stack.

#### Scenario: importing the CLI emits no SOCKS warning
- **WHEN** the CLI module is imported with default warning settings
- **THEN** neither `SOCKS` nor `DependencyWarning` appears in the emitted output

## MODIFIED Requirements

### Requirement: commands MUST use documented exit codes
Commands MUST use the documented exit codes: 0 for success, 1 when `validate`
finds invalid documents or when a batch ingest finishes with per-file failures,
and 2 for execution errors (missing files, uninitialized project, provider
failures, usage errors).

#### Scenario: validate failure exits 1
- **WHEN** `validate` finds at least one invalid document
- **THEN** the exit code is 1

#### Scenario: batch ingest partial failure exits 1
- **WHEN** a batch ingest processes several files and at least one fails
- **THEN** the exit code is 1

#### Scenario: execution error exits 2
- **WHEN** a command fails because of a missing file or a missing project
- **THEN** the exit code is 2
