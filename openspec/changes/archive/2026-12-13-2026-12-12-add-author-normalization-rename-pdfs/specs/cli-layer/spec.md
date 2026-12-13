# Spec delta: cli-layer

## MODIFIED Requirements

### Requirement: the CLI MUST expose a rename-pdfs command
`oc rename-pdfs [directorio] [--apply] [--model <modelo>]` MUST scan
`directorio` (default `.`) for `*.pdf` files (case-insensitive extension,
non-recursively, sorted by filename), extract author and title from the
first three pages of each PDF with the local LLM, and render a Rich table
with columns `Original`, `Propuesto` and `Estado`. It MUST NOT rename any
file unless `--apply` is passed (dry-run by default). After extraction the
CLI MUST normalize the author with the core function
`normalizar_autor_desde_perfiles(autor, <directorio>/_meta/perfiles)`: on a
match the canonical entity name MUST be used to build the proposed
filename; on `None` the row MUST show `⚠️ Autor no normalizado` with `-` as
the proposal and the file MUST NOT be renamed, even with `--apply`. The
proposed name MUST follow `Autor__Titulo.pdf`: whitespace as `_`, `__`
between author and title, original letter case kept and accents stripped.
Per-file problems MUST be reported in the table without aborting the batch:
invalid JSON or empty fields → `⚠️ Revisar manualmente` and no rename, a PDF
without text → skipped with a warning, an already-existing destination → a
red warning and the file left untouched (never overwritten). The model MUST
come from `--model` when given, otherwise from `config.yaml`; a missing
`config.yaml` MUST fail with a red error suggesting `oc init` and `oc
setup`. After the table, when at least one row is unnormalized, the command
MUST print the yellow two-line message `⚠️ N autores no normalizados. Crea
perfiles con:` followed by `  oc generate profile "Nombre del autor"`,
where N is the number of unnormalized rows; this summary MUST NOT change
the exit code. The command MUST exit 0 on success or dry-run and 2 when
`directorio` does not exist, `config.yaml` is missing, or the LLM fails. It
MUST NOT read or modify project documents.

#### Scenario: dry-run shows the table and renames nothing
- **WHEN** the directory holds `12345.pdf` whose first pages mention Gabriel García Márquez and Cien años de soledad, and `_meta/perfiles/` declares that entity
- **THEN** a table row shows `12345.pdf` and `Gabriel_Garcia_Marquez__Cien_anos_de_soledad.pdf` with state `⏳ Pendiente`, the file keeps its original name and the exit code is 0

#### Scenario: --apply renames to the proposed name
- **WHEN** `oc rename-pdfs --apply` runs on the same directory with the same profile
- **THEN** the file is renamed to `Gabriel_Garcia_Marquez__Cien_anos_de_soledad.pdf` with state `✓ Renombrado` and the exit code is 0

#### Scenario: --apply renames to the canonical entity name
- **WHEN** `oc rename-pdfs --apply` runs, the LLM returns author `Joseph A. Schumpeter` and title `Capitalismo, socialismo y democracia`, and `_meta/perfiles/joseph-a-schumpeter.md` declares `entidad: Joseph Alois Schumpeter` with `variantes` including `Joseph A. Schumpeter`
- **THEN** the file is renamed to `Joseph_Alois_Schumpeter__Capitalismo,_socialismo_y_democracia.pdf` with state `✓ Renombrado` and the exit code is 0

#### Scenario: an author without a profile is not renamed
- **WHEN** the LLM returns an author matching no profile `entidad` or `variante` while another PDF's author matches one
- **THEN** the unmatched row shows `⚠️ Autor no normalizado` with `-` as proposal and keeps its original name, the matched row is still processed, and the exit code is 0

#### Scenario: missing profiles block every rename
- **WHEN** `_meta/perfiles/` does not exist
- **THEN** every extractable row shows `⚠️ Autor no normalizado`, nothing is renamed even with `--apply`, the yellow summary is printed and the exit code is 0

#### Scenario: the summary counts unnormalized authors
- **WHEN** two rows end unnormalized
- **THEN** the yellow lines `⚠️ 2 autores no normalizados. Crea perfiles con:` and `  oc generate profile "Nombre del autor"` are printed after the table and the exit code is 0

#### Scenario: invalid JSON marks the file for manual review
- **WHEN** the LLM replies with prose for one PDF while another PDF succeeds and a profile declares that second PDF's author
- **THEN** the first row shows `⚠️ Revisar manualmente` and keeps its original name, the second is still processed, and the exit code is 0

#### Scenario: a scanned PDF is skipped with a warning
- **WHEN** a PDF has no extractable text in its first three pages
- **THEN** its row shows `⚠️ Sin texto`, it is not renamed, and the exit code is 0

#### Scenario: an existing destination is never overwritten
- **WHEN** the proposed name already exists in the directory and a profile declares the extracted author
- **THEN** the source file keeps its name, the row shows a red `⚠️ Destino existe`, remaining PDFs are still processed, and the exit code is 0

#### Scenario: a missing directory fails with exit 2
- **WHEN** `directorio` does not exist
- **THEN** a red error names the path and the exit code is 2

#### Scenario: a missing config fails with exit 2
- **WHEN** there is no `config.yaml` in the working directory
- **THEN** a red error mentions `oc init` and `oc setup` and the exit code is 2

#### Scenario: an unreachable LLM fails with exit 2
- **WHEN** Ollama is not running (the provider raises on the first PDF)
- **THEN** a red error is shown and the exit code is 2

#### Scenario: no PDFs reports yellow and exits 0
- **WHEN** the directory contains no `*.pdf` files
- **THEN** the yellow `No se encontraron archivos PDF` message is shown and the exit code is 0

#### Scenario: --model overrides the configured model
- **WHEN** `--model llama3.2` is passed while `config.yaml` sets another model
- **THEN** the LLM provider is built with `llama3.2` and extraction proceeds

#### Scenario: files are processed in sorted order
- **WHEN** the directory holds `b.pdf` and `a.pdf`
- **THEN** the table lists `a.pdf` before `b.pdf`
