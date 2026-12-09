## ADDED Requirements

### Requirement: the CLI MUST expose an export obsidian command
`oc export obsidian [--output <ruta>] [--clean]` MUST take no positional
arguments, MUST NOT read `config.yaml` and MUST NOT make any LLM call; it MUST
delegate to `core.export.obsidian.exportar_obsidian(Path.cwd(), salida,
clean=clean)` where `salida` is `_export/obsidian` by default and the path
given with `--output <ruta>` otherwise — its parent directories MUST be created
when missing. A missing project MUST exit 2 through the red `oc init` error.
On success it MUST print the green message `✓ N documentos exportados a
<ruta>` (the path as typed by the user, `_export/obsidian` by default) and exit
0; when documents were skipped for invalid frontmatter it MUST also print the
yellow message `Aviso: M documentos con frontmatter inválido omitidos`. When
the project has no valid documents it MUST print the yellow message
`No hay documentos válidos que exportar`, MUST NOT create the output folder
and MUST exit 0. Every file under `00_inbox/` and `10_docs/` MUST remain
byte-identical after the command.

#### Scenario: the vault is exported to the default path
- **WHEN** `oc export obsidian` runs in a project with two valid documents
- **THEN** `_export/obsidian/<id>.md` exists for each document, the green message names `_export/obsidian` and the exit code is 0

#### Scenario: --output chooses the folder and creates its parents
- **WHEN** `--output salida/vault` is passed
- **THEN** the files land in `salida/vault/` (created if missing) and the green message names `salida/vault`

#### Scenario: --clean removes orphans from previous exports
- **WHEN** `_export/obsidian/` holds a file for a deleted document and `--clean` is passed
- **THEN** that orphan is gone while the current documents are written

#### Scenario: skipped documents are reported in yellow
- **WHEN** the project holds one valid and one invalid-frontmatter file
- **THEN** the green message says `1 documentos exportados` and the yellow `Aviso: 1 documentos con frontmatter inválido omitidos` follows

#### Scenario: an empty project warns without creating the folder
- **WHEN** the project has no valid documents
- **THEN** the yellow `No hay documentos válidos que exportar` message is shown, `_export/` does not exist and the exit code is 0

#### Scenario: an uninitialized project fails with oc init
- **WHEN** neither `00_inbox/` nor `10_docs/` exists
- **THEN** the red `oc init` error is shown and the exit code is 2

#### Scenario: the command runs without config.yaml or an LLM
- **WHEN** the project has no `config.yaml`
- **THEN** the export completes normally and the exit code is 0

#### Scenario: the originals are never modified
- **WHEN** the command runs successfully
- **THEN** every file under `00_inbox/` and `10_docs/` is byte-identical afterwards
