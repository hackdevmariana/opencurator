## MODIFIED Requirements

### Requirement: the CLI MUST expose a split command
`oc split <documento>` MUST be a top-level command taking the document
resolved by exact id or file stem, with the options `--llm`, `--pattern
<regex>`, `--from-index <ruta>`, `--dry-run` and `--output <ruta>`, and MUST
NOT perform any line scanning or slicing itself: detection and writing MUST
be delegated to `core.generation.split`. A missing document or a missing
project MUST exit with code 2 (the usual red error, `oc init` when
`00_inbox/` and `10_docs/` are absent). The default strategy MUST be the
heuristic and MUST NOT read `config.yaml`; only `--llm` MUST load the config
and create the LLM (missing config → exit 2; provider failure → red error,
exit 2). An invalid `--pattern` MUST exit with code 2. `--from-index <ruta>`
MUST read a UTF-8 text file with one chapter title per line, MUST ignore
blank lines and lines whose trimmed form starts with `#`, MUST NOT read
`config.yaml` and MUST NOT call any LLM; combining `--from-index` with
`--llm` or with `--pattern` MUST raise `ValueError` (red error, exit 2,
message `--from-index no puede combinarse con --llm ni --pattern.`) before
any document or index file is read. A missing or unreadable index file MUST
exit with code 2 (standard red error); an index that yields no usable title
MUST print the yellow message `El índice '<ruta>' no contiene ningún título.`,
write nothing and exit 0. In index mode every index title absent from the
body MUST print the yellow warning `Aviso: no se encontró '<titulo>' en el
cuerpo` and be ignored, and when no index title is found in the body the
command MUST print the yellow message
`No se encontró ningún título del índice en '<documento>'`, write nothing and
exit 0. `--dry-run` MUST print one
`· <posición> — <título>` line per detected point plus a summary, MUST NOT
write any file and MUST exit with code 0, in every mode. When no section is
detected the command MUST print the yellow message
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

#### Scenario: --from-index splits a flattened document
- **WHEN** `--from-index indice.txt` is passed on a body with no `##` or `Capítulo` headings whose plain lines contain the index titles
- **THEN** one chapter per found title (plus the preamble chapter when present) is written and the success message names the folder

#### Scenario: --from-index combines only with dry-run and output
- **WHEN** `--from-index indice.txt --dry-run` is passed
- **THEN** the `·` lines for the index points are printed, nothing is written and the exit code is 0

#### Scenario: --from-index with --llm fails with exit 2
- **WHEN** `--from-index indice.txt --llm` is passed
- **THEN** the red error `--from-index no puede combinarse con --llm ni --pattern.` is shown and the exit code is 2, before any file is read

#### Scenario: --from-index with --pattern fails with exit 2
- **WHEN** `--from-index indice.txt --pattern "^Cap"` is passed
- **THEN** the red exclusivity error is shown and the exit code is 2

#### Scenario: a missing index title warns but the rest still splits
- **WHEN** the index lists three titles and one does not occur in the body
- **THEN** the yellow `Aviso: no se encontró '<titulo>' en el cuerpo` warning is printed for that title and the remaining titles drive the split

#### Scenario: no index title found exits 0 with a yellow message
- **WHEN** none of the index titles occurs in the body
- **THEN** the yellow `No se encontró ningún título del índice en '<documento>'` message is shown, no folder is created and the exit code is 0

#### Scenario: an index without usable titles exits 0
- **WHEN** the index file contains only blank lines and `#` comments
- **THEN** the yellow `El índice '<ruta>' no contiene ningún título.` message is shown, nothing is written and the exit code is 0
