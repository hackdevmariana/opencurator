## ADDED Requirements

### Requirement: the CLI MUST expose a rename command
The CLI MUST expose `oc rename <ruta>`, which cleans filenames in three steps:
(1) remove the dangerous characters `()[]{}\/#?*:'"<>|`, (2) replace each space
with an underscore, and (3) strip leading and trailing underscores and hyphens
from the file stem, preserving the extension via `os.path.splitext`. Accents
(á, é, í, ó, ú, ñ) and letter case MUST be preserved. Spaces MUST NOT be
collapsed: two spaces MUST yield two underscores. YAML files MUST never be
renamed.

#### Scenario: a single file is renamed
- **WHEN** `oc rename --yes "archivo (1).pdf"` is run
- **THEN** the file is renamed to `archivo_1.pdf` and a table with the old and
  the new name is displayed

#### Scenario: accents and case are preserved
- **WHEN** `oc rename --yes "Socialismo cálculo económico.pdf"` is run
- **THEN** the file is renamed to `Socialismo_cálculo_económico.pdf`

#### Scenario: multiple spaces are not collapsed
- **WHEN** `oc rename --yes "archivo  nombre.pdf"` is run
- **THEN** the file is renamed to `archivo__nombre.pdf`

#### Scenario: leading and trailing hyphens are removed from the stem
- **WHEN** `oc rename --yes "---archivo---.pdf"` is run
- **THEN** the file is renamed to `archivo.pdf`

#### Scenario: a directory renames only PDF files
- **WHEN** `oc rename --yes <dir>` is run on a directory containing PDF, Markdown
  and YAML files
- **THEN** only the PDF files are renamed and every other file is left untouched

#### Scenario: --all renames every file except YAML and dotfiles
- **WHEN** `oc rename --all --yes <dir>` is run
- **THEN** non-dotfiles of any extension are renamed except `.yaml`/`.yml`, and
  hidden (dot) files are skipped

#### Scenario: colliding names get numeric suffixes
- **WHEN** two input files would map to the same target name, or the target name
  already exists on disk and is not a file being renamed in the same batch
- **THEN** the command appends `-1`, `-2`, … before the extension
  (`fichero-1.pdf`, `fichero-2.pdf`, …), never overwrites a file, and shows the
  actual before/after names in the table

#### Scenario: --dry-run shows the plan without changing files
- **WHEN** `oc rename --dry-run <ruta>` is run
- **THEN** the before/after table is displayed and no file on disk is modified

#### Scenario: confirmation is required without --yes
- **WHEN** `oc rename <ruta>` is run without `--yes` and without `--dry-run`
- **THEN** a confirmation prompt is shown and declining leaves the files
  untouched

#### Scenario: files whose names are already clean are reported as unchanged
- **WHEN** no transformation changes the name of a file
- **THEN** the file is not renamed and it is counted as "sin cambios" in the
  summary

#### Scenario: a missing path exits 2
- **WHEN** `oc rename no-existe/` is run
- **THEN** a red error message is shown without a traceback and the exit code
  is 2

### Requirement: rename MUST not rename YAML files
The `rename` command MUST never modify `.yaml` or `.yml` files: in directory
mode they are skipped, and a single YAML file argument MUST be rejected with an
error.

#### Scenario: a single YAML file is rejected
- **WHEN** `oc rename config.yaml` is run
- **THEN** an error explains that YAML files must be renamed manually before
  ingesting and the exit code is 2
