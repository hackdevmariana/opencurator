## ADDED Requirements

### Requirement: the CLI MUST expose a split command
`oc split <documento>` MUST be a top-level command taking the document
resolved by exact id or file stem, with the options `--llm`, `--pattern
<regex>`, `--dry-run` and `--output <ruta>`, and MUST NOT perform any line
scanning or slicing itself: detection and writing MUST be delegated to
`core.generation.split`. A missing document or a missing project MUST exit
with code 2 (the usual red error, `oc init` when `00_inbox/` and `10_docs/`
are absent). The default strategy MUST be the heuristic and MUST NOT read
`config.yaml`; only `--llm` MUST load the config and create the LLM (missing
config → exit 2; provider failure → red error, exit 2). An invalid
`--pattern` MUST exit with code 2. `--dry-run` MUST print one
`· <posición> — <título>` line per detected point plus a summary, MUST NOT
write any file and MUST exit with code 0. When no section is detected the
command MUST print the yellow message
`No se detectaron secciones en '<documento>'`, MUST NOT write any file and
MUST exit with code 0. On success it MUST write the chapter files (to
`--output` when given, creating parent directories, otherwise to the default
folder next to the original) and MUST print the green message
`✓ N capítulos creados en <ruta>` naming the real destination folder.

#### Scenario: a heuristic split writes the chapter folder
- **WHEN** the document body contains `Capítulo 1` and `Capítulo 2` headings and the command runs without flags
- **THEN** the folder next to the original contains `cap-01.md` and `cap-02.md` and the success message names that folder

#### Scenario: dry-run shows the points without writing
- **WHEN** `--dry-run` is passed on a document with three detected sections
- **THEN** three `·` lines and a summary are printed, no folder is created and the exit code is 0

#### Scenario: no detected sections exit 0 with a yellow message
- **WHEN** the body contains no matching pattern
- **THEN** the yellow `No se detectaron secciones en '<documento>'` message is shown, nothing is written and the exit code is 0

#### Scenario: a custom pattern drives the split
- **WHEN** `--pattern "^Libro \\d+"` is passed on a body whose only matches are `Libro 1` and `Libro 2`
- **THEN** exactly two chapters are created

#### Scenario: --llm uses the model for detection
- **WHEN** `--llm` is passed and the model selects two candidate positions
- **THEN** the config is loaded, two chapters are created and the message reports them

#### Scenario: an invalid pattern fails with exit 2
- **WHEN** `--pattern "["` is passed
- **THEN** a red error is shown and the exit code is 2

#### Scenario: --output writes elsewhere
- **WHEN** `--output salida/libro` is passed and two sections are detected
- **THEN** the chapters are created under `salida/libro/` and the message names that folder

#### Scenario: an uninitialized project fails with oc init
- **WHEN** neither `00_inbox/` nor `10_docs/` exists
- **THEN** a red error tells the user to run `oc init` and the exit code is 2
