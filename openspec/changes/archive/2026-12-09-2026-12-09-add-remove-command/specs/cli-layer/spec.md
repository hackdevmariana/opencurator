## ADDED Requirements

### Requirement: the CLI MUST expose a remove command
`oc remove <documento> [--cascade] [--yes]` MUST take exactly one positional
argument (the document id or file stem), MUST NOT read `config.yaml` and MUST
NOT call any LLM; it MUST resolve the document with
`core.query.leer_metadatos(Path.cwd(), ...)` and MUST delegate the graph work
to `core.query.referencias_entrantes` and `core.query.eliminar_documento`. An
unknown document and a missing project MUST each exit 2 through the red
error (the `oc init` message for the latter). When incoming references exist
and `--cascade` was not passed, the command MUST exit 2 with the red core
`ValueError` (the reference counts and the `--cascade` hint) WITHOUT showing
the confirmation prompt and WITHOUT deleting or modifying any file.
Otherwise it MUST confirm interactively `¿Eliminar '<id>'?` (default no)
unless `--yes` is given: a negative answer MUST print the yellow
`Cancelado. No se eliminó ningún archivo.` message and exit 0 without
writing anything. On success it MUST print the green message
`✓ Documento '<id>' eliminado; N referencias purgadas en M documentos`
(with `N = 0` and `M = 0` when nothing was purged) and exit 0. Every file
other than the deleted document and the rewritten frontmatter of the purged
documents MUST remain byte-identical, and `_meta/`, `_export/` and chapter
folders MUST NOT be touched.

#### Scenario: the confirmation prompt deletes the document
- **WHEN** `oc remove alfa` runs with no incoming references and the user answers `y`
- **THEN** `alfa.md` is gone, the green `✓ Documento 'alfa' eliminado; 0 referencias purgadas en 0 documentos` message is shown and the exit code is 0

#### Scenario: --yes skips the prompt
- **WHEN** `oc remove alfa --yes` runs without stdin input
- **THEN** no `¿Eliminar` prompt appears, the file is deleted and the exit code is 0

#### Scenario: a negative confirmation cancels without writing
- **WHEN** the user answers `n`
- **THEN** the yellow `Cancelado. No se eliminó ningún archivo.` message is shown, `alfa.md` still exists byte-identical and the exit code is 0

#### Scenario: references without --cascade fail before prompting
- **WHEN** another document points to `alfa` and `--cascade` is not given
- **THEN** the red error states the number of references, the number of documents holding them and the `--cascade` hint, no `¿Eliminar` prompt is shown, no file changes and the exit code is 2

#### Scenario: --cascade purges and reports the counts
- **WHEN** `beta` holds a relation and `gamma` a `basado_en` to `alfa` and `oc remove alfa --cascade --yes` runs
- **THEN** `alfa.md` is gone, both entries are gone from `beta` and `gamma` with their bodies unchanged, the green message reports `2 referencias purgadas en 2 documentos` and the exit code is 0

#### Scenario: an unknown document exits 2
- **WHEN** `oc remove fantasma --yes` runs in a valid project
- **THEN** a red error names the missing document, no file is modified and the exit code is 2

#### Scenario: an uninitialized project fails with oc init
- **WHEN** neither `00_inbox/` nor `10_docs/` exists
- **THEN** the red `oc init` error is shown and the exit code is 2

#### Scenario: remove runs without config.yaml or an LLM
- **WHEN** the project has documents but no `config.yaml`
- **THEN** the deletion completes, no config is read and the exit code is 0
