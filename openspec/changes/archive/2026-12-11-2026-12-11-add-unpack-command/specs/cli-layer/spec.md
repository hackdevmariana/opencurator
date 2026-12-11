## ADDED Requirements

### Requirement: the CLI MUST expose an unpack command
`oc unpack [directorio]` MUST be a subcommand that extracts every `*.zip`
file (matching the extension case-insensitively) directly inside
`directorio` (default `.`), non-recursively and in sorted filename order.
It MUST NOT call any LLM, MUST NOT read `config.yaml` and MUST NOT require
an initialized project. For each archive it MUST extract every member
preserving the internal structure, MUST create missing directories and MUST
NOT overwrite any existing file (members whose target already exists are
skipped). When no zip files are found it MUST print the yellow message
`No se encontraron archivos ZIP` and exit 0. On success it MUST print the
green message `✓ N archivos ZIP descomprimidos en <directorio>` — where N is
the number of zip files processed and `<directorio>` is the directory as
given — and exit 0. When `directorio` does not exist or is not a directory
it MUST print a red error naming it and exit 2. A corrupt or unreadable
archive, and any member whose path escapes `directorio`, MUST abort with a
red error naming the archive and exit 2.

#### Scenario: extracts a zip preserving the internal structure
- **WHEN** the directory holds `fuentes.zip` containing `sub/documento.md`
- **THEN** `sub/documento.md` exists in the same directory, the green message counts 1 and the exit code is 0

#### Scenario: existing files are never overwritten
- **WHEN** `a.txt` already exists with content `original` and the zip holds an `a.txt` with different content
- **THEN** `a.txt` still contains `original`, the zip still counts as processed and the exit code is 0

#### Scenario: uppercase extension is detected
- **WHEN** the directory holds only `Fuentes.ZIP`
- **THEN** it is extracted, the green message counts 1 and the exit code is 0

#### Scenario: nested zips are ignored
- **WHEN** a zip file lives in a subdirectory of `directorio`
- **THEN** it is not extracted and does not count toward N

#### Scenario: no zips reports yellow and exits 0
- **WHEN** the directory contains no zip files
- **THEN** the yellow `No se encontraron archivos ZIP` message is shown and the exit code is 0

#### Scenario: multiple zips are processed in sorted order
- **WHEN** the directory holds `b.zip` and `a.zip`
- **THEN** both are extracted, `a.zip` before `b.zip`, the green message counts 2 and the exit code is 0

#### Scenario: a missing directory fails with exit 2
- **WHEN** `directorio` does not exist (or is not a directory)
- **THEN** a red error names the path and the exit code is 2

#### Scenario: the command runs without config, LLM or project
- **WHEN** `oc unpack` runs in a plain directory with no `config.yaml` and no `00_inbox/` or `10_docs/`
- **THEN** extraction proceeds normally and the exit code is 0

#### Scenario: a corrupt archive fails with exit 2
- **WHEN** a file named `roto.zip` is not a valid zip archive
- **THEN** a red error names the file and the exit code is 2

#### Scenario: members escaping the directory are rejected
- **WHEN** a zip contains a member whose path resolves outside `directorio` (e.g. `../fuera.txt`)
- **THEN** a red error names the archive and the exit code is 2
