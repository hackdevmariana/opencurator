# Spec delta: cli-layer

## MODIFIED Requirements

### Requirement: the CLI MUST expose a triage command
`oc triage <directorio> [--apply]` MUST classify mixed files (PDF, MD, TXT) in an arbitrary directory into subcategories for human review before ingestion. It MUST NOT require an initialized project. A missing `<directorio>` or a path that is not a directory MUST fail with a red error and exit 2. Only `.pdf`, `.md` and `.txt` files directly inside `<directorio>` (non-recursive) MUST be classified; other extensions MUST be skipped with a yellow count and never moved. By default the command MUST run in dry-run mode: no file MAY be moved, a Rich table with the columns `Archivo`, `Categoría propuesta` and `Destino` MUST be printed, the yellow hint `Para aplicar: oc triage <directorio> --apply` MUST follow, and the exit code MUST be 1 when there are pending moves; when the directory holds no classifiable file the yellow message `No hay archivos para clasificar` MUST be printed and the exit code is 0. The allowed categories are `Libro`, `Articulo`, `Ensayo`, `Capitulo`, `Resumen`, `Resena`, `Anuncio`, `Legislacion` and `Otro`; each one MUST get its own `triage/<categoria>/` folder, including `Resumen`, `Resena`, `Anuncio` and `Legislacion`. When the LLM reports `confianza: baja` the `Categoría propuesta` cell MUST show the yellow marker `⚠️ baja` next to the category; `alta` and `media` MUST NOT be marked, and confidence MUST NOT affect the destination folder. Classification MUST show a Rich progress bar (spinner + MofN) while the batch runs. With `--apply` the command MUST create `<directorio>/triage/<categoria>/` and move each file into the folder of its proposed category; when the destination already exists the file MUST be left in place with a yellow `⚠️ Destino existe` row and MUST NOT be overwritten. A file that cannot be read or whose classification fails (LLM error, unusable JSON, category outside the allowed set) MUST be reported as `Desconocido`, moved to `<directorio>/triage/errores/` with a yellow warning, and MUST NOT abort the batch. On `--apply` success the command MUST print a green `✓ N archivos clasificados`; when errors occurred it MUST also print a yellow warning naming `triage/errores/` and exit 1, otherwise exit 0. The command MUST delegate text extraction and classification to `core.classification` and MUST NOT embed the prompt or the JSON parsing.

The command MUST require the LLM configuration only when at least one scanned classifiable file will reach classification. When no page-count filter flag is active, this preserves the existing behavior: a missing `config.yaml` MUST fail with the red error suggesting `oc setup` and exit 2 before classifying. When a page-count filter flag is active, the command MUST evaluate the page filter before loading config/LLM; if every classifiable file is rejected by a known page count (or there are no classifiable files), the command MUST NOT require `config.yaml` and MUST NOT invoke the LLM; if at least one file is accepted by the page filter or has an unknown page count, a missing `config.yaml` MUST fail with the red error suggesting `oc setup` and exit 2.

When at least one of `--min-pages` or `--max-pages` is provided, the command MUST apply the deterministic page-count filter before any LLM call for each scanned classifiable file. `--min-pages` and `--max-pages` MUST accept integers `>= 0` and default to `None` (unbounded). If a provided value is negative, or if both are provided and `--min-pages` is greater than `--max-pages`, the command MUST fail with a red error and exit 2. Bounds are inclusive. The command MUST NOT extract page counts when neither flag is provided.

For an active page-count filter, the Rich table MUST include a `Páginas` column with the columns in order `Archivo`, `Páginas`, `Categoría propuesta`, `Destino`. A file whose page count is known and below `--min-pages` MUST be reported as rejected too short with its actual page count, category `Rechazado (demasiado corto)`, and destination `triage/_rejected/`; it MUST NOT be sent to the LLM. A file whose page count is known and above `--max-pages` MUST be reported as rejected too long with its actual page count, category `Rechazado (demasiado largo)`, and destination `triage/_rejected/`; it MUST NOT be sent to the LLM. A file whose page count cannot be determined (non-PDF, encrypted/corrupt/unreadable PDF) MUST pass through the page filter, MUST be reported with a yellow warning naming the file and the unknown page count, MUST show `desconocido` in the `Páginas` column, and MUST continue to normal LLM classification. A zero-page PDF is a known count and MUST be evaluated by the same range rules.

When the page-count filter is active, the command MUST print a summary reporting accepted (passed the page filter), rejected too short, rejected too long, and skipped due to unknown page count, and MUST print one line per rejected file including its filename and actual page count. In dry-run mode it MUST NOT move files and MUST NOT write logs; if any file would be moved (rejected by page count or classified), the exit code MUST be 1. With `--apply`, rejected files MUST be moved to `<directorio>/triage/_rejected/` and accepted/unknown files MUST follow the normal category classification/move flow; a rejected destination that already exists MUST leave the source in place, show a yellow `⚠️ Destino existe` row, and MUST NOT be overwritten. On `--apply`, the command MUST append one JSON object line to `<directorio>/_meta/triage_page_filter.jsonl` only when a rejected file is actually moved successfully; the line MUST include `timestamp` (UTC ISO 8601), `archivo`, `paginas`, `motivo`, `min_pages`, `max_pages`, and `destino`. Dry-run, unknown files, accepted files, destination collisions, and failed moves MUST NOT create log lines. The `_meta/` directory MUST be created only when writing a log line. Rejections by page count are expected outcomes: with `--apply`, if there are no classification errors the command MUST exit 0 even when files were rejected.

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
- **WHEN** `oc triage descargas` runs with no page-count filter active in a cwd without `config.yaml`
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

#### Scenario: min-pages rejects a short PDF before LLM
- **WHEN** `oc triage descargas --min-pages 10 --apply` runs over a readable 3-page PDF and a readable 15-page PDF
- **THEN** the 3-page PDF is reported as `Rechazado (demasiado corto)` with `3` pages, moved to `descargas/triage/_rejected/`, and never sent to the LLM, while the 15-page PDF is classified normally

#### Scenario: max-pages rejects a long PDF
- **WHEN** `oc triage descargas --max-pages 200 --apply` runs over a readable 250-page PDF
- **THEN** the PDF is reported as `Rechazado (demasiado largo)` with `250` pages and moved to `descargas/triage/_rejected/`

#### Scenario: unknown page count passes with warning
- **WHEN** `oc triage descargas --min-pages 10 --apply` runs over a `.md` file and an encrypted PDF
- **THEN** both files are not rejected by page count, each produces a yellow unknown-page warning, the table shows `desconocido` in `Páginas`, and both continue to normal LLM classification

#### Scenario: dry-run with page filter writes nothing
- **WHEN** `oc triage descargas --min-pages 10` runs over a 3-page PDF
- **THEN** the output reports the would-be rejection and page count, no file is moved, no `_rejected/` directory or JSONL log is created, and the exit code is 1

#### Scenario: invalid page bounds exit 2
- **WHEN** `oc triage descargas --min-pages 20 --max-pages 10` runs
- **THEN** a red error explains the invalid range and the exit code is 2

#### Scenario: all files rejected by pages do not require config
- **WHEN** `oc triage descargas --min-pages 10 --apply` runs in a cwd without `config.yaml` and every classifiable file has a known page count below 10
- **THEN** the command does not load config, does not call the LLM, moves rejected files to `triage/_rejected/`, writes the rejection log lines, and exits 0

#### Scenario: rejected destination collision does not overwrite
- **WHEN** `oc triage descargas --min-pages 10 --apply` runs and `descargas/triage/_rejected/libro.pdf` already exists
- **THEN** the source file stays in place, the table shows a yellow `⚠️ Destino existe` row, no file is overwritten, and no JSONL log line is appended for that file
