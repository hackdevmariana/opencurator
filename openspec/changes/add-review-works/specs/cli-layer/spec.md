## ADDED Requirements

### Requirement: the CLI MUST expose a review-works command
`oc review-works` MUST review document authorship without reading
`config.yaml` and without any LLM call, delegating the inventory to
`core.query.listar_obras_por_autor(Path.cwd())`. The command MUST accept the
options `--author <nombre>`, `--unknown-only`, `--dry-run` and
`--export-csv <ruta>` and MUST NOT take positional arguments. The author
filter MUST match case- and accent-insensitively by comparing the
`normalizar_autor` tokens of the query as a subset of the normalized author
keys, so `mises` matches `ludwig mises`; `--unknown-only` restricts the view
to the `desconocido` group and MAY be combined with `--author`. With
`--export-csv` the command MUST write a UTF-8 CSV file with the header
`autor,título,id,ruta` — one row per work, `autor` being the original author
string or `desconocido` when it is None — MUST print a confirmation naming
the row count and MUST NOT enter the interactive mode. With `--dry-run` the
command MUST only display the works and MUST NOT modify any file. In
interactive mode (neither `--export-csv` nor `--dry-run`) the command MUST
iterate the author groups in core order, and before painting each group MUST
re-read the inventory so previous assignments and corrections are reflected;
for each group it MUST display its works with the state `✓` when the work has
a recorded author and `?` when it has none, then offer the numbered menu `1`
Confirmar todas las marcadas con ✓, `2` Asignar autor a una obra sin autor
(?), `3` Corregir autor de todas las obras de este grupo, `4` Saltar este
autor and `5` Salir; option 2 MUST be offered only when the group has `?`
works and option 3 MUST be offered only when the group has works with a
recorded author. Option 2 MUST ask for the work by number (restricted to `?`
works) and then for the new author with `Prompt.ask`, and on a value MUST
rewrite only that document's frontmatter with
`model_copy(update={"autor": [nuevo]})` while preserving the Markdown body
unchanged. Option 3 MUST ask only for the new author with `Prompt.ask` (no
work selection) and on a value MUST rewrite every work of the group with
`model_copy(update={"autor": [nuevo]})` while preserving each Markdown body
unchanged, then print a confirmation naming the number of updated works
(singular for exactly one). Both options MUST leave every file untouched on
blank input. After a successful correction (option 3) the command MUST
re-read the inventory and repaint the same author group while it still
exists; a successful assignment (option 2) MUST advance to the next author.
Options 1 and 4 MUST advance to the next author without writing and option 5
MUST end the command. Confirmation MUST NOT persist any state.
An empty project MUST print a no-works message and exit 0. An uninitialized
project MUST surface the usual `oc init` error with exit code 2, and a failed
export or rewrite MUST surface as a red error with exit code 2 and no
traceback.

#### Scenario: no arguments lists every author with their works
- **WHEN** `oc review-works` runs in a project with works by Mises, works by Hoppe and unattributed works
- **THEN** each author group is displayed with its works marked `✓`, the `desconocido` group is displayed with `?`, and the exit code is 0

#### Scenario: --author filters accent-insensitively
- **WHEN** `oc review-works --author mises` runs in a project that has works by `Ludwig von Mises`
- **THEN** the Mises group is displayed and other authors are not

#### Scenario: --unknown-only shows only unattributed works
- **WHEN** `oc review-works --unknown-only` runs
- **THEN** only the `desconocido` group with its `?` works is displayed

#### Scenario: --export-csv writes the agreed columns
- **WHEN** `oc review-works --export-csv obras.csv` runs in a project with attributed and unattributed works
- **THEN** `obras.csv` contains the header `autor,título,id,ruta`, one row per work with `desconocido` as the author of unattributed works, and the exit code is 0

#### Scenario: --dry-run never modifies files
- **WHEN** `oc review-works --dry-run` runs
- **THEN** the works are displayed, no menu is offered and every document file is unchanged

#### Scenario: interactive assignment updates the frontmatter
- **WHEN** the interactive mode offers the `desconocido` group and the user picks option 2, work `1` and the author `Ludwig von Mises`
- **THEN** that document's `autor` becomes `["Ludwig von Mises"]`, its Markdown body is preserved, and the exit code is 0

#### Scenario: interactive correction updates every work of the group
- **WHEN** the interactive mode offers a group of two works marked `✓` and the user picks option 3 and the new author `Miguel Anxo Bastos`
- **THEN** both documents' `autor` become `["Miguel Anxo Bastos"]`, their Markdown bodies are preserved, the command prints `✓ 2 obras actualizadas`, and the exit code is 0

#### Scenario: blank author cancels the assignment or correction
- **WHEN** the interactive assignment or correction prompt receives empty input
- **THEN** the document file is unchanged and the menu is shown again

#### Scenario: an uninitialized project fails clearly
- **WHEN** neither `00_inbox/` nor `10_docs/` exists
- **THEN** a red error tells the user to run `oc init` and the exit code is 2
