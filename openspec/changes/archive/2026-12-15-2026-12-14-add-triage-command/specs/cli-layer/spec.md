# Spec delta: cli-layer

## ADDED Requirements

### Requirement: the CLI MUST expose a triage command
`oc triage <directorio> [--apply]` MUST classify mixed files (PDF, MD, TXT) in an arbitrary directory into subcategories for human review before ingestion. It MUST NOT require an initialized project, but it MUST require the LLM configuration: a missing `config.yaml` MUST fail with the red error suggesting `oc setup` and exit 2, and a missing `<directorio>` or a path that is not a directory MUST fail with a red error and exit 2. Only `.pdf`, `.md` and `.txt` files directly inside `<directorio>` (non-recursive) MUST be classified; other extensions MUST be skipped with a yellow count and never moved. By default the command MUST run in dry-run mode: no file MAY be moved, a Rich table with the columns `Archivo`, `Categoría propuesta` and `Destino` MUST be printed, the yellow hint `Para aplicar: oc triage <directorio> --apply` MUST follow, and the exit code MUST be 1 when there are pending moves; when the directory holds no classifiable file the yellow message `No hay archivos para clasificar` MUST be printed and the exit code is 0. The allowed categories are `Libro`, `Articulo`, `Ensayo`, `Capitulo`, `Resumen`, `Resena`, `Anuncio`, `Legislacion` and `Otro`; each one MUST get its own `triage/<categoria>/` folder, including `Resumen`, `Resena`, `Anuncio` and `Legislacion`. When the LLM reports `confianza: baja` the `Categoría propuesta` cell MUST show the yellow marker `⚠️ baja` next to the category; `alta` and `media` MUST NOT be marked, and confidence MUST NOT affect the destination folder. Classification MUST show a Rich progress bar (spinner + MofN) while the batch runs. With `--apply` the command MUST create `<directorio>/triage/<categoria>/` and move each file into the folder of its proposed category; when the destination already exists the file MUST be left in place with a yellow `⚠️ Destino existe` row and MUST NOT be overwritten. A file that cannot be read or whose classification fails (LLM error, unusable JSON, category outside the allowed set) MUST be reported as `Desconocido`, moved to `<directorio>/triage/errores/` with a yellow warning, and MUST NOT abort the batch. On `--apply` success the command MUST print a green `✓ N archivos clasificados`; when errors occurred it MUST also print a yellow warning naming `triage/errores/` and exit 1, otherwise exit 0. The command MUST delegate text extraction and classification to `core.classification` and MUST NOT embed the prompt or the JSON parsing.

#### Scenario: dry-run shows the table without moving anything
- **WHEN** `oc triage descargas` runs with three `.md` files and no config missing
- **THEN** a table lists each file with its proposed category and `triage/<categoria>/` destination, the yellow apply hint is printed, no file has moved, and the exit code is 1

#### Scenario: apply moves files into category folders
- **WHEN** `oc triage descargas --apply` runs where the LLM classifies two files as `Libro` and one as `Ensayo`
- **THEN** the files live under `descargas/triage/Libro/` and `descargas/triage/Ensayo/`, the green summary `✓ 3 archivos clasificados` is printed, and the exit code is 0

#### Scenario: low confidence marks the row without changing the destination
- **WHEN** `oc triage descargas --apply` runs and the LLM answers `{"categoria": "Resumen", "confianza": "baja"}`
- **THEN** the table cell reads `Resumen ⚠️ baja` in yellow, the file lands in `descargas/triage/Resumen/`, and the exit code is 0

#### Scenario: a missing directory exits 2
- **WHEN** `oc triage noexiste` runs
- **THEN** a red error names the directory and the exit code is 2

#### Scenario: missing config exits 2 suggesting setup
- **WHEN** `oc triage descargas` runs in a cwd without `config.yaml`
- **THEN** a red error suggests running `oc setup` and the exit code is 2

#### Scenario: an empty directory reports yellow and exits 0
- **WHEN** `oc triage descargas` runs over a directory with no `.pdf`, `.md` or `.txt` file
- **THEN** the yellow message `No hay archivos para clasificar` is printed and the exit code is 0

#### Scenario: a failed file goes to errores without aborting the batch
- **WHEN** `oc triage descargas --apply` runs and one PDF is unreadable while two files classify fine
- **THEN** the two files land in their category folders, the unreadable one lands in `descargas/triage/errores/` reported as `Desconocido` with a yellow warning, a yellow warning line names `triage/errores/`, and the exit code is 1

#### Scenario: an existing destination is not overwritten
- **WHEN** `--apply` runs and `descargas/triage/Libro/libro.md` already exists
- **THEN** the source file stays in place, the table shows a yellow `⚠️ Destino existe` row, and nothing was overwritten

#### Scenario: other extensions are skipped
- **WHEN** `oc triage descargas --apply` runs over a directory holding one `.docx` and one `.md`
- **THEN** the `.md` is classified and moved, the `.docx` stays untouched with a yellow skip count, and the exit code is 0
