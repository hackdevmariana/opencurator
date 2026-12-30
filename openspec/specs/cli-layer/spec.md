# cli-layer Specification

## Purpose
TBD - created by archiving change add-cli-layer. Update Purpose after archive.
## Requirements
### Requirement: the CLI MUST expose init, ingest and validate as thin commands
The Typer application MUST expose `init`, `ingest pdf`, `ingest url` and
`validate`, delegating conversion, metadata extraction and assembly to
`core.ingestion`; the CLI layer MUST only perform file I/O and console output.

#### Scenario: help lists the commands
- **WHEN** the application runs with `--help`
- **THEN** the output lists `init`, `ingest` and `validate` and the exit code is 0

#### Scenario: ingest exposes pdf and url subcommands
- **WHEN** `ingest --help` runs
- **THEN** the output lists the `pdf` and `url` subcommands and the exit code is 0

### Requirement: init MUST create the project structure and config.yaml
The command MUST create `00_inbox/`, `10_docs/`, `raw/` and `_meta/` plus a basic
`config.yaml` under the target route (default `.`), and MUST refuse to overwrite
an existing `config.yaml`. The generated `config.yaml` MUST use the nested LLM
structure with `version`, `llm.default_provider` and `llm.providers`, defaulting
to a local Ollama provider.

#### Scenario: empty directory is initialized
- **WHEN** `init` runs in an empty directory
- **THEN** the four folders and `config.yaml` exist, `config.yaml` defines
  `llm.default_provider` as `ollama` with an `ollama` entry under `llm.providers`,
  and the exit code is 0

#### Scenario: existing config.yaml is not overwritten
- **WHEN** `init` runs where `config.yaml` already exists
- **THEN** a red error is shown, `config.yaml` is unchanged and the exit code is 2

### Requirement: ingest pdf MUST run the pipeline and save the document to the inbox
The command MUST convert the PDF with `convertir_pdf`, persist the raw text with
`guardar_crudo`, extract metadata with `extraer_metadatos` through the configured
LLM provider, assemble with `ensamblar_documento` passing `procesamiento` and
`generacion`, write `00_inbox/<id>.md` using `to_markdown`, and print a Rich
summary. When the source file stem contains `__` (the `Autor__Titulo.pdf`
convention), the document id MUST be derived from the stem with
`sugerir_id_desde_nombre` from `core/`, taking priority over the id derived from
the LLM-proposed title; otherwise the id MUST come from the proposed title as
today.

#### Scenario: valid PDF produces an inbox document and a raw file
- **WHEN** `ingest pdf` runs on a fixture PDF with a working provider
- **THEN** `00_inbox/<id>.md` exists with valid frontmatter, `raw/<hex>.md`
  exists, and the exit code is 0

#### Scenario: missing file shows a red error without traceback
- **WHEN** `ingest pdf` runs on a nonexistent path
- **THEN** a clear error message is shown, the output has no "Traceback", and the
  exit code is 2

#### Scenario: summary shows identity and integrity data
- **WHEN** `ingest pdf` succeeds
- **THEN** the output contains the document id, the titulo and the hash_cuerpo

#### Scenario: existing document with the same id is overwritten
- **WHEN** `ingest pdf` produces an id that already exists in `00_inbox/`
- **THEN** the file is overwritten and the exit code is 0

#### Scenario: semantic filename preserves the id
- **WHEN** `ingest pdf` converts `Autor__Titulo.pdf` and the LLM proposes a
  different title
- **THEN** the document id is `autor__titulo`, derived from the filename stem
  instead of the proposed title, and the exit code is 0

### Requirement: ingest url MUST run the same pipeline from convertir_url
The command MUST follow the same pipeline using `convertir_url`; download or
extraction failures MUST surface as red messages.

#### Scenario: successful extraction produces an inbox document
- **WHEN** `ingest url` runs and the extractor returns content
- **THEN** `00_inbox/<id>.md` exists and the exit code is 0

#### Scenario: download failure shows a red error without traceback
- **WHEN** the download fails
- **THEN** a clear error is shown, the output has no "Traceback", and the exit
  code is 2

### Requirement: validate MUST check every Markdown file in inbox and docs
The command MUST read each `*.md` in `00_inbox/` and `10_docs/`, parse each file
with `DocumentoMetadata.desde_markdown`, print a Rich table with per-file status
and errors plus totals, and MUST NOT embed parsing logic itself.

#### Scenario: all files valid are reported with totals
- **WHEN** both folders contain only valid documents
- **THEN** the table lists them as valid, totals show the valid count and the
  exit code is 0

#### Scenario: invalid file shows its specific error
- **WHEN** one file has an unknown frontmatter field
- **THEN** its row shows the filename and the specific error, totals count it as
  invalid, and the exit code is 1

#### Scenario: uninitialized project shows a red error
- **WHEN** neither `00_inbox/` nor `10_docs/` exists
- **THEN** a red error tells the user to run `init` and the exit code is 2

### Requirement: the CLI MUST render core exceptions as red messages without tracebacks
`FileNotFoundError`, `ValidationError`, `ValueError` and provider errors MUST be
caught and displayed as clear red terminal messages; Python tracebacks MUST NOT
appear in the output.

#### Scenario: core exception is rendered as a message
- **WHEN** a core function raises during a command
- **THEN** the output contains the error text and does not contain "Traceback"

### Requirement: commands MUST use documented exit codes
Commands MUST use the documented exit codes: 0 for success, 1 when `validate`
finds invalid documents, when a batch ingest finishes with per-file failures or
when `deduplicate` finds duplicates that it did not remove, and 2 for execution
errors (missing files, uninitialized project, provider failures, usage errors).

#### Scenario: validate failure exits 1
- **WHEN** `validate` finds at least one invalid document
- **THEN** the exit code is 1

#### Scenario: batch ingest partial failure exits 1
- **WHEN** a batch ingest processes several files and at least one fails
- **THEN** the exit code is 1

#### Scenario: deduplicate with unremoved duplicates exits 1
- **WHEN** `deduplicate --dry-run` finds duplicate groups
- **THEN** the exit code is 1

#### Scenario: execution error exits 2
- **WHEN** a command fails because of a missing file or a missing project
- **THEN** the exit code is 2

### Requirement: setup MUST interactively generate the LLM configuration
The `setup` command MUST guide the user to create a valid nested `config.yaml`
(selecting a provider and model) and MUST fail with clear messages instead of
producing an invalid or empty configuration. It MUST detect Ollama via
`shutil.which` and, when present, list local models with `ollama list` on a
best-effort basis (never crashing if the command fails).

#### Scenario: ollama detected produces a nested config
- **WHEN** `setup` runs, Ollama is detected and the user confirms using it
- **THEN** a `config.yaml` is written with `llm.default_provider: ollama` and a
  `providers.ollama` entry containing the chosen model and base_url, and the exit
  code is 0

#### Scenario: missing ollama is reported clearly and an external provider can be chosen
- **WHEN** `setup` runs and Ollama is not detected
- **THEN** a clear warning is shown and the user can still configure an external
  provider, producing a valid nested `config.yaml` and exit code 0

#### Scenario: existing config is not overwritten without confirmation
- **WHEN** `setup` runs where `config.yaml` already exists and the user declines
  overwriting
- **THEN** `config.yaml` is unchanged and the command exits 0

#### Scenario: the generated config is accepted by load_config
- **WHEN** `setup` writes `config.yaml`
- **THEN** `load_config()` validates it into an `AppConfig` with a default
  provider that exists in `providers`

### Requirement: ingest url MUST accept a .txt file with a URL list
When the argument is not a URL and ends in `.txt`, `ingest url` MUST read one URL
per line, ignoring blank lines and lines starting with `#`, and ingest every URL
following the same pipeline and exit-code rules as the PDF batch. A directory
argument MUST be rejected with a message telling the user to pass a `.txt` file.

#### Scenario: a .txt file with two URLs ingests both
- **WHEN** `ingest url` runs on a `.txt` file containing two valid URLs and
  extraction succeeds
- **THEN** two documents are written to `00_inbox/`, the final table lists both,
  and the exit code is 0

#### Scenario: blank lines and comments are ignored
- **WHEN** the `.txt` file contains empty lines or `#` comments between URLs
- **THEN** those lines are not processed and the exit code is 0 when the URLs
  succeed

#### Scenario: directory argument is rejected
- **WHEN** `ingest url` receives a directory
- **THEN** a clear error explains that a `.txt` file with URLs must be used and
  the exit code is 2

### Requirement: the CLI MUST expose a generate command group
The application MUST expose a `generate` command group with `glossary` and
`profile <nombre_entidad>` subcommands. Both MUST validate that the project
exists. `generate glossary` MUST read the Markdown documents in `00_inbox/` and
`10_docs/`, delegate glossary construction to `core.generation` with the
configured LLM, write the result to `_meta/glosario.md` (overwriting it), and
show progress while definitions are generated. `generate profile` MUST search
the entity's mentions in the same documents, delegate profile construction to
`core.generation`, write the result to `_meta/perfiles/<slug>.md` (overwriting
it) and show progress while its sections are generated. Before touching the
filesystem for project discovery, LLM setup or artifact creation, `generate
profile` MUST compute the target slug and MUST reject an entity whose slug is
empty or contains no alphanumeric character with a red error stating that the
entity name is not valid and exit code 2, without writing an artifact.
`generate profile` MUST accept a `--quick` flag that requests a single LLM call
for all three sections, intended for entities with 1-2 mentions. `generate
profile` MUST accept an optional `--variantes <lista>` flag holding alternative
spellings of the entity name separated by commas, and an optional
`--auto-variantes` flag that derives common mutations of the entity name with
`generar_variantes_automaticas` from `core/`. When either flag is given the CLI
MUST compute the new variants in `core/` and pass them to the renderer, which
merges them with the variants already declared in an existing profile
(case-insensitive duplicates removed, existing entries win). When neither flag
is given the profile MUST NOT gain a `variantes` field beyond the preservation
that regeneration already performs. Both flags MAY be combined; the CLI MUST
NOT embed the generation or merge logic. `generate profile` MUST accept a
`--force` flag (alias `--standalone`) that creates the profile without
searching for mentions: when given, the command MUST skip the document search,
MUST NOT call the LLM or require `config.yaml`, MUST write
`_meta/perfiles/<slug>.md` with the agreed profile format skeleton (frontmatter
with `entidad`, `generado` and empty `obras`, the four standard sections with
the `_(no disponible)_` placeholder and no reference entries) and MUST report
`Perfil creado en modo standalone (sin documentos ingeridos)` in the summary
instead of the mention count. Project initialization MUST still be required:
without `00_inbox/` or `10_docs/` the command fails with exit 2 suggesting `oc
init`, and an invalid slug MUST still fail with exit 2 without writing an
artifact. `--force` MUST combine with `--variantes` and `--auto-variantes`,
MUST take precedence when mentions exist, and `--quick` MUST have no effect
with it. When no document mentions the entity, `generate profile` MUST fail
with a clear, actionable error and exit code 2 without writing an artifact
unless `--force` is given.
`generate profile` MUST accept a `--skip-existing` flag (alias `--if-missing`)
implementing an ensure-exists operation. When `_meta/perfiles/<slug>.md` does
not exist, the command MUST create the standalone skeleton exactly as `--force`
does — no document search, no LLM call, no `config.yaml` required — applying
`--variantes` and `--auto-variantes` when given. When the profile already
exists, the command MUST NOT write anything, MUST NOT add or merge `variantes`
(manual curation is respected), MUST print a yellow warning
`Perfil <entidad>: ya existe, omitido.` and MUST exit 0 without the creation
summary. `--skip-existing` MUST take precedence over `--force`: when both flags
are given and the profile exists, the command MUST skip. `--skip-existing` MUST
NOT relax any precondition: the slug MUST still be validated before touching
the filesystem (exit 2 when invalid) and the project MUST still be initialized
(exit 2 suggesting `oc init`). Exit codes are 0 when the profile is created or
skipped and 2 when the slug is invalid or the project is not initialized; the
exit code 1 for failed sections does not apply because no LLM is called.
Generation logic MUST live in `core/`; the CLI MUST
NOT embed it.

#### Scenario: generate is listed in help
- **WHEN** the application runs with `--help`
- **THEN** `generate` appears as a command group and the exit code is 0

#### Scenario: glossary requires an initialized project
- **WHEN** `generate glossary` runs without `00_inbox/` or `10_docs/`
- **THEN** a red error tells the user to run `init` and the exit code is 2

#### Scenario: glossary writes the artifact
- **WHEN** `generate glossary` runs in an initialized project with documents
- **THEN** `_meta/glosario.md` is written, a summary reports the number of terms
  and documents, and the exit code is 0

#### Scenario: glossary continues when a definition fails
- **WHEN** the LLM fails for one term while generating the glossary
- **THEN** `_meta/glosario.md` is still written with a placeholder for that term,
  the failure is reported, and the exit code is 1

#### Scenario: profile rejects an invalid entity name
- **WHEN** `generate profile "."` runs
- **THEN** a red error states that the entity name is not valid, no file is
  created under `_meta/perfiles/`, and the exit code is 2

#### Scenario: profile writes the artifact
- **WHEN** `generate profile "Ludwig von Mises"` runs in an initialized project
  where the entity appears in documents
- **THEN** `_meta/perfiles/ludwig-von-mises.md` is written, a summary reports the
  number of mentions and documents, and the exit code is 0

#### Scenario: profile quick mode uses one LLM call
- **WHEN** `generate profile "Ludwig von Mises" --quick` runs with matching
  documents
- **THEN** exactly one LLM call is made, the artifact is written and the exit
  code is 0

#### Scenario: profile stores manual variantes
- **WHEN** `generate profile "Joseph Alois Schumpeter" --variantes "Joseph A. Schumpeter,Schumpeter"` runs with matching documents
- **THEN** the frontmatter of the written profile declares `variantes` with
  `Joseph A. Schumpeter` and `Schumpeter`, and the exit code is 0

#### Scenario: profile generates automatic variantes
- **WHEN** `generate profile "Joseph Alois Schumpeter" --auto-variantes` runs
  with matching documents
- **THEN** the frontmatter `variantes` include `Joseph A. Schumpeter`,
  `Joseph Schumpeter`, `Schumpeter`, `joseph alois schumpeter`,
  `JOSEPH ALOIS SCHUMPETER` and `joseph a. schumpeter`, with no exact
  duplicates, sorted alphabetically, and the exit code is 0

#### Scenario: profile combines both variantes flags
- **WHEN** `generate profile "Joseph Alois Schumpeter" --auto-variantes --variantes "Prof. Schumpeter"` runs with matching documents
- **THEN** the frontmatter `variantes` include every automatic variant plus
  `Prof. Schumpeter`, and the exit code is 0

#### Scenario: profile without variantes flags declares no variantes
- **WHEN** `generate profile "Joseph Alois Schumpeter"` runs with matching
  documents and no profile exists yet
- **THEN** the written frontmatter has no `variantes` key and the exit code is 0

#### Scenario: force creates the profile without documents
- **WHEN** `generate profile "Joseph Alois Schumpeter" --force` runs in an
  initialized project where no document mentions the entity
- **THEN** `_meta/perfiles/joseph-alois-schumpeter.md` is written with the
  profile format skeleton and empty works, the summary contains
  `Perfil creado en modo standalone (sin documentos ingeridos)` and the exit
  code is 0

#### Scenario: force requires an initialized project
- **WHEN** `generate profile "Mises" --force` runs without `00_inbox/` or
  `10_docs/`
- **THEN** a red error suggests running `oc init` and the exit code is 2

#### Scenario: force does not require config
- **WHEN** `generate profile "Mises" --force` runs in an initialized project
  without `config.yaml`
- **THEN** the profile is written and the exit code is 0

#### Scenario: force combines with auto variantes
- **WHEN** `generate profile "Joseph Alois Schumpeter" --force --auto-variantes`
  runs
- **THEN** the frontmatter declares the automatic `variantes` and the exit code
  is 0

#### Scenario: force does not bypass slug validation
- **WHEN** `generate profile "." --force` runs
- **THEN** a red error states that the entity name is not valid, no file is
  created under `_meta/perfiles/`, and the exit code is 2

#### Scenario: profile fails clearly when the entity is absent
- **WHEN** `generate profile "Entidad Inexistente"` runs and no document
  mentions it
- **THEN** a red error names the entity and suggests checking the spelling or
  ingesting more documents, and the exit code is 2

#### Scenario: skip-existing creates the profile when missing
- **WHEN** `generate profile "Joseph Alois Schumpeter" --skip-existing` runs
  in an initialized project where no document mentions the entity and no
  profile exists yet
- **THEN** `_meta/perfiles/joseph-alois-schumpeter.md` is written with the
  profile format skeleton, the summary contains
  `Perfil creado en modo standalone (sin documentos ingeridos)`, and the exit
  code is 0

#### Scenario: skip-existing skips an existing profile
- **WHEN** `generate profile "Ludwig von Mises" --skip-existing` runs and
  `_meta/perfiles/ludwig-von-mises.md` already exists
- **THEN** no file is written, a yellow warning states
  `Perfil Ludwig von Mises: ya existe, omitido.`, no creation summary is
  printed, and the exit code is 0

#### Scenario: skip-existing does not touch variantes of an existing profile
- **WHEN** `generate profile "Ludwig von Mises" --skip-existing
  --auto-variantes` runs and the profile already exists
- **THEN** the profile file is left byte for byte unchanged (no `variantes` are
  added or merged), the warning is printed, and the exit code is 0

#### Scenario: skip-existing wins over force
- **WHEN** `generate profile "Ludwig von Mises" --skip-existing --force` runs
  and the profile already exists
- **THEN** the profile is skipped with no write, the warning is printed, and
  the exit code is 0

#### Scenario: skip-existing requires an initialized project
- **WHEN** `generate profile "Mises" --skip-existing` runs without
  `00_inbox/` or `10_docs/`
- **THEN** a red error suggests running `oc init` and the exit code is 2

#### Scenario: skip-existing does not bypass slug validation
- **WHEN** `generate profile "." --skip-existing` runs
- **THEN** a red error states that the entity name is not valid, no file is
  created under `_meta/perfiles/`, and the exit code is 2

#### Scenario: skip-existing does not require config
- **WHEN** `generate profile "Joseph Alois Schumpeter" --skip-existing` runs
  in an initialized project without `config.yaml` and no profile exists yet
- **THEN** the profile is written in standalone mode and the exit code is 0

### Requirement: CLI output MUST NOT leak third-party dependency warnings
Running any command MUST NOT print warnings such as the urllib3
`DependencyWarning` about missing SOCKS support; these MUST be filtered before
importing the ingestion stack.

#### Scenario: importing the CLI emits no SOCKS warning
- **WHEN** the CLI module is imported with default warning settings
- **THEN** neither `SOCKS` nor `DependencyWarning` appears in the emitted output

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

### Requirement: glossary retry MUST regenerate only failed terms
`generate glossary` MUST accept a `--retry-failed` option. With it, the command
MUST read the existing `_meta/glosario.md`, keep every definition that is not the
`_(definición no disponible)_` placeholder, and regenerate only the terms whose
definition is the placeholder or that do not appear in the file yet, calling the
LLM exclusively for those terms. Parsing MUST derive each term's key with the
slug function and MUST ignore the `*(también aparece como: …)*` line and the
single-document marker so they are not duplicated on re-render. The command MUST
rewrite the whole glossary, preserving the valid definitions. It MUST exit 2 with
a clear error when the glossary file does not exist, exit 0 when no term needs
regeneration, and exit 1 when failures remain.

#### Scenario: only placeholders are regenerated
- **WHEN** the existing glossary has three placeholder terms and other valid
  definitions, and `--retry-failed` runs
- **THEN** exactly three LLM calls are made, the valid definitions are preserved,
  and the exit code is 0

#### Scenario: retry without an existing glossary fails clearly
- **WHEN** `--retry-failed` runs and `_meta/glosario.md` does not exist
- **THEN** a red error tells the user to generate the glossary first and the
  exit code is 2

#### Scenario: retry with nothing to do
- **WHEN** every term in the existing glossary already has a valid definition
- **THEN** no LLM call is made, a message reports there are no failed terms, and
  the exit code is 0

### Requirement: the CLI MUST expose a deduplicate command
`oc deduplicate` MUST scan every `.md` file in `00_inbox/` and `10_docs/`, read
`hash_cuerpo` from each document's frontmatter and group the files that share
the same non-null hash. Documents without valid frontmatter or without
`hash_cuerpo` MUST be skipped with a yellow warning and MUST NOT abort the
command. For every group of two or more files the command MUST show a Rich
`Panel` with numbered options (`[1]`, `[2]`, ...), each listing the file name,
its `fecha_creacion` date and its `titulo`, and MUST ask `¿Qué archivo
conservar?` with `rich.prompt.Prompt.ask` restricted to the presented numbers;
the chosen file MUST be kept and the other files of the group deleted from
disk. `--remove-oldest` MUST skip the prompt and keep the file with the earliest
`fecha_creacion` (ties broken by file name), deleting the rest. `--dry-run` MUST
show which file would be kept and which deleted and MUST NOT delete anything.
When stdin is not a TTY and `--remove-oldest` is not given, the command MUST
behave as if `--remove-oldest` were given. The command MUST print a final
summary `Eliminados: N archivos · Conservados: M archivos`, where `M` counts the
Markdown files that remain in both directories. It MUST exit 0 when there are
no duplicates or every group was processed, 1 when duplicates were found but
not removed (`--dry-run` or an interrupted selection), and 2 for execution
errors.

#### Scenario: duplicate groups are detected by hash
- **WHEN** three documents exist and two of them share the same `hash_cuerpo`
- **THEN** exactly one duplicate group is reported, containing those two files

#### Scenario: --dry-run deletes nothing
- **WHEN** duplicates exist and `oc deduplicate --dry-run` runs
- **THEN** every file is still on disk, the plan is displayed and the exit code
  is 1

#### Scenario: --remove-oldest keeps the oldest file
- **WHEN** a duplicate group exists and `oc deduplicate --remove-oldest` runs
- **THEN** the file with the earliest `fecha_creacion` is kept, the others are
  deleted and the exit code is 0

#### Scenario: no duplicates exit 0
- **WHEN** every document has a distinct `hash_cuerpo`
- **THEN** the command reports no duplicates and exits 0

#### Scenario: interactive selection keeps the chosen file
- **WHEN** duplicates exist and the user answers the prompt with one of the
  presented numbers
- **THEN** that file is kept, the rest of the group is deleted and the exit code
  is 0

#### Scenario: non-interactive input falls back to --remove-oldest
- **WHEN** stdin is not a TTY and no flag is given
- **THEN** the command keeps the oldest file of each group without prompting

#### Scenario: a document without a hash is skipped
- **WHEN** a Markdown file has no frontmatter or no `hash_cuerpo`
- **THEN** a yellow warning is shown, that file is not grouped and the remaining
  groups are still processed

### Requirement: the CLI MUST expose a normalize command
`oc normalize [ruta]` MUST clean the Markdown bodies of the `.md` files of
`00_inbox/` and `10_docs/` (or of the file or directory given as `ruta`) by
removing artificial line breaks, hyphenated word splits and page-numbering
lines, and MUST then rewrite the frontmatter `hash_cuerpo:` with
`DocumentoMetadata.calcular_hash` of the cleaned body. Only the body MAY be
cleaned: the frontmatter MUST be preserved byte for byte except for
`hash_cuerpo`. Cleaning MUST NOT alter lines inside fenced code blocks and
MUST NOT join a line with a following Markdown block start (`#`, `-`, `*`,
`+`, `>`, `|`, a backtick, `N.` or `N)`). `--page-numbering` MUST apply only
the page-numbering and blank-line collapsing rules; `--line-breaks` MUST
apply only the line-joining rules; when neither or both flags are given both
kinds of cleanup MUST be applied. `--dry-run` MUST NOT modify any file and
MUST show `Se normalizaría: <archivo>` with a unified diff of the body inside
a Rich `Panel`. Files without valid frontmatter MUST be reported as
`Omitido:` and left untouched. The command MUST print
`Archivos procesados: N · Modificados: M` and MUST exit 0 on a normal run; a
missing path MUST exit 2.

#### Scenario: default normalization cleans breaks, hyphens and pagination
- **WHEN** a document body contains `el ga-\nto`, `Pérez-\nReverte`, a line
  with only `42` and `esto es\nuna prueba`
- **THEN** the body becomes `el gato`, `Pérez-Reverte`, no page line and
  `esto es una prueba`, and `hash_cuerpo` is updated while every other
  frontmatter field stays unchanged

#### Scenario: --page-numbering only removes page lines
- **WHEN** `oc normalize --page-numbering` runs on a document with a `42` line
  and a `el ga-\nto` cut
- **THEN** the `42` line is removed and the hyphenated cut is preserved

#### Scenario: --line-breaks only joins lines
- **WHEN** `oc normalize --line-breaks` runs on a document with a `42` line
  and a `el ga-\nto` cut
- **THEN** the cut becomes `gato` and the `42` line is preserved

#### Scenario: --dry-run shows a diff without writing
- **WHEN** `oc normalize --dry-run` runs on a document that would change
- **THEN** no file is modified, `Se normalizaría: <archivo>` and a diff panel
  are displayed and `hash_cuerpo` stays the same

#### Scenario: markdown structure is preserved
- **WHEN** a body contains `Termina la frase.\n# Siguiente título` or a
  paragraph followed by a list item `- siguiente item`
- **THEN** the heading and the list item start their own lines

#### Scenario: fenced code is untouched
- **WHEN** a body contains a fenced code block with double spaces and hyphen
  cuts
- **THEN** the block content is byte-identical after normalization

#### Scenario: a single file can be given
- **WHEN** `oc normalize 00_inbox/doc.md` runs
- **THEN** only that file is processed

#### Scenario: a single directory can be given
- **WHEN** `oc normalize 10_docs` runs
- **THEN** only the `.md` files of that directory are processed

#### Scenario: files without frontmatter are skipped
- **WHEN** a `.md` file has no valid frontmatter
- **THEN** a yellow `Omitido:` warning is shown and the file is not modified

#### Scenario: a missing path fails clearly
- **WHEN** the given `ruta` does not exist
- **THEN** a red error is printed and the exit code is 2

#### Scenario: the summary reports totals
- **WHEN** the command finishes normally
- **THEN** `Archivos procesados: N · Modificados: M` is printed and the exit
  code is 0

### Requirement: the CLI MUST expose a checknames command
`oc checknames` MUST review every `.md` file in `00_inbox/` and `10_docs/`
(or only the directory given with `--directory`) and, for each file, MUST show
a separator, the file name, a Rich `Panel` with the body (frontmatter removed
and at most `max(1, shutil.get_terminal_size().lines - 10)` lines, marking a
truncation with `…`) and a numbered menu: `[1]` keep the current name, `[2]`
change it completely, `[3]` edit the current name, `[4]` skip the file, `[5]`
exit the command. The choice MUST be read with `rich.prompt.Prompt.ask`
restricted to `1`-`5`. Option 2 MUST ask `Nuevo nombre (sin extensión .md):`
and option 3 MUST ask for the current name with the current name as default.
A new name MUST be rejected when it is empty, contains any of
`()[]{}\/#?*:'"<>|` or ends in a space or an underscore; a trailing `.md`
MUST be stripped and the prompt MUST repeat until a valid name is given. The
"same as current name" error MUST apply only to option 2; in option 3 an empty
answer (accepting the default) or the unchanged current name MUST count as a
maintained name and MUST NOT be treated as an error. When the target file
already exists the command MUST ask whether to overwrite (defaulting to no)
and MUST ask for another name when the answer is no. Renaming MUST happen
only after validation and MUST also rewrite the frontmatter `id:` with
`slugificar` of the new file stem so both stay consistent. `--dry-run` MUST
show `Se renombraría: <origen> → <destino>` and `Se actualizaría también el
id del frontmatter: <id_actual> → <id_nuevo>` without touching the filesystem,
`--limit N` MUST review only the first N files (N < 1 is an execution error)
and `--directory` MUST review a single directory (a missing directory is an
execution error). When stdin is not a TTY the command MUST print a red error
and exit 2 before reading any document. A final panel MUST summarize
`Archivos revisados`, `Nombres mantenidos`, `Nombres cambiados`, `Nombres
modificados` and `Archivos saltados`; the command MUST exit 0 on a normal run,
including option `[5]`.

#### Scenario: a file preview and menu are shown
- **WHEN** `oc checknames --limit 1` runs on an interactive terminal with one
  Markdown document
- **THEN** the file name, the beginning of its body inside a panel and the five
  numbered options are displayed

#### Scenario: option 1 keeps the current name
- **WHEN** the user answers `1`
- **THEN** the file is not renamed, the next file is reviewed and the summary
  counts one maintained name

#### Scenario: option 2 renames the file
- **WHEN** the user answers `2` and then a valid new name
- **THEN** the file is renamed to `<name>.md` and the summary counts one changed
  name

#### Scenario: option 3 edits the current name
- **WHEN** the user answers `3` and edits the name offered as default
- **THEN** the file is renamed to the edited name and the summary counts one
  modified name

#### Scenario: option 3 with Enter keeps the current name
- **WHEN** the user answers `3` and accepts the default (Enter) or types the
  current name unchanged
- **THEN** the file is not renamed, no error is shown and the summary counts
  one maintained name

#### Scenario: renaming syncs the frontmatter id
- **WHEN** a file is renamed to `Nuevo Nombre`
- **THEN** the frontmatter `id:` becomes `nuevo-nombre` and the summary counts
  the change

#### Scenario: option 4 skips the file
- **WHEN** the user answers `4`
- **THEN** the file is left untouched and the summary counts one skipped file

#### Scenario: option 5 exits the command
- **WHEN** the user answers `5`
- **THEN** no further files are reviewed and the summary is displayed

#### Scenario: invalid names are rejected and asked again
- **WHEN** the user enters an empty name, `malo(1)` or a name ending in `_`
- **THEN** a red error explains the problem and the name is requested again

#### Scenario: an existing target asks before overwriting
- **WHEN** the chosen name already exists and the user rejects overwriting
- **THEN** the file is not renamed and a new name is requested

#### Scenario: --dry-run does not rename
- **WHEN** `oc checknames --dry-run` runs and the user chooses to change a name
- **THEN** the original file stays untouched and the intended rename is
  displayed

#### Scenario: --limit reviews only the first N files
- **WHEN** `oc checknames --limit 2` runs on a project with more documents
- **THEN** only the first two files are reviewed

#### Scenario: --directory reviews a single directory
- **WHEN** `oc checknames --directory 10_docs` runs
- **THEN** only the Markdown files of that directory are reviewed

#### Scenario: a non-interactive stdin fails clearly
- **WHEN** stdin is not a TTY
- **THEN** a red error is printed and the exit code is 2

### Requirement: the CLI MUST expose an mcp command
`oc mcp [ruta]` MUST start the MCP server over stdio for the project at
`ruta` (default: the current working directory). When the optional `mcp`
dependency is not installed the command MUST print a clear error to stderr
that includes `pip install -e '.[mcp]'` and MUST exit with code 2 before
starting the server. When `ruta` does not exist or is not a directory the
command MUST fail with exit code 2. While serving, the command MUST write
nothing to stdout because stdout is the MCP protocol channel.

#### Scenario: missing mcp extra fails clearly
- **WHEN** `oc mcp` runs in an environment without the `mcp` extra
- **THEN** an error mentioning `pip install -e '.[mcp]'` is written to stderr and the exit code is 2

#### Scenario: a missing path fails with exit 2
- **WHEN** `oc mcp /ruta/inexistente` runs
- **THEN** the exit code is 2

#### Scenario: a valid project starts the stdio server without stdout noise
- **WHEN** `oc mcp` runs for a valid project with the `mcp` extra installed
- **THEN** the server runs over stdio and no non-protocol output is written to stdout

### Requirement: the CLI MUST expose a search command
`oc search <consulta>` MUST delegate matching to
`core.query.buscar_documentos(Path.cwd(), consulta, campo=campo)` without
reimplementing any matching logic: the CLI layer only formats the result.
`--campo` MUST default to `texto` and MUST be passed through to core, so an
invalid value surfaces as the `ValueError` of `buscar_documentos` rendered by
the generic red-message handler with exit code 2 (the CLI MUST NOT pre-validate
the value). `--limite N` MUST default to 20 and MUST limit only the rows
displayed, never the reported total; `N < 1` MUST be an execution error (red
message, exit 2). Results MUST be rendered as a Rich table with the columns
`id`, `titulo` and `snippet`, using the snippet returned by core without any
further truncation, followed by the summary line `Coincidencias: N` where `N`
is the total number of matches before applying `--limite`. When there are no
matches the table MUST still be rendered (with no rows) followed by
`(sin coincidencias)` and the command MUST exit 0. An uninitialized project
MUST surface the usual `oc init` error with exit code 2.

#### Scenario: matches are listed with the core snippet
- **WHEN** `oc search "cálculo económico"` finds three documents
- **THEN** the table shows three rows with `id`, `titulo` and the snippet
  produced by `buscar_documentos`, the summary reads `Coincidencias: 3` and
  the exit code is 0

#### Scenario: no matches is not an execution error
- **WHEN** `oc search "zzz-inexistente"` finds nothing
- **THEN** the table has no rows, `(sin coincidencias)` is printed and the
  exit code is 0

#### Scenario: an empty query behaves as no matches
- **WHEN** `oc search ""` runs in an initialized project
- **THEN** `(sin coincidencias)` is printed and the exit code is 0

#### Scenario: an invalid campo fails with a red message
- **WHEN** `oc search "algo" --campo titulo` runs
- **THEN** a red message shows the `buscar_documentos` error listing the valid
  fields, no traceback appears and the exit code is 2

#### Scenario: --limite limits rows but not the reported total
- **WHEN** five documents match and `oc search "algo" --limite 2` runs
- **THEN** the table shows exactly two rows, the summary reads
  `Coincidencias: 5` and the exit code is 0

#### Scenario: --limite below 1 fails
- **WHEN** `oc search "algo" --limite 0` runs
- **THEN** a red message is shown and the exit code is 2

#### Scenario: an uninitialized project fails clearly
- **WHEN** neither `00_inbox/` nor `10_docs/` exists
- **THEN** a red error tells the user to run `oc init` and the exit code is 2

### Requirement: the CLI MUST expose a stats command
`oc stats` MUST take no arguments, MUST NOT call any LLM and MUST NOT read
`config.yaml`: it MUST delegate every computation to
`core.query.estadisticas(Path.cwd())` and only render the returned
`Estadisticas`. The output MUST be Rich panels titled `Documentos`, `Autores`,
`Conceptos y tags` and `Glosario y perfiles`, with small tables: `Documentos`
shows `Total: N`, the lines `Notas totales: M` (the `notas_totales` value),
`Relaciones totales: R` (the `relaciones_totales` value) and
`Criterios: N` (the `criterios_totales` value, ALWAYS shown) and
`Vencidos: N` (the `vencidos` value, ALWAYS shown), and the tables
`Por directorio` (keys `00_inbox` and `10_docs`), `Por estado` and `Por tipo`;
when the project holds at least one relation, `Documentos` MUST additionally
show a table headed `Por tipo de relación` with one row per type and its count,
ordered count descending then type ascending, and it MUST be omitted when there
are no relations; when the project holds at least one criterion, `Documentos`
MUST additionally show a table headed `Por nivel de criterio` with one row per
level and its count, ordered by level ascending, and it MUST be omitted when
there are none; when the project holds at least one expired document,
`Documentos` MUST additionally show a table headed `Por nivel de confianza`
with one row per observed confidence level among the expired documents
(documents without `nivel_confianza` counted as `sin_verificar`), ordered by
level ascending, and it MUST be omitted when there are none; `Autores` shows
the top 5 groups
of authors with the columns `Autor` (the most frequent original form of the
group) and `Documentos`; `Conceptos y tags` shows a table headed `Conceptos`
with the top 10 concepts and the number of documents that contain each one,
and a table headed `Tags` with the top 10 tags and their document counts;
`Glosario y perfiles` shows `Términos: N`, `Definiciones placeholder: M` (how
many definitions equal the `_(definición no disponible)_` placeholder) and
`Perfiles: P`. When `_meta/glosario.md` does not exist the two glossary lines
MUST be omitted, the yellow warning `Aviso: no existe '_meta/glosario.md'; se
omite el bloque del glosario.` MUST be printed and the command MUST continue
with `Perfiles` and exit 0. The command MUST exit 0 on a normal run
(including an empty project) and 2 when the project is missing.

#### Scenario: stats renders without an LLM or config.yaml
- **WHEN** `oc stats` runs in an initialized project that has documents but no
  `config.yaml`
- **THEN** the four panels are rendered with the counts and the exit code is 0

#### Scenario: stats shows the total note count
- **WHEN** the project's documents hold three notes in total
- **THEN** the `Documentos` panel includes the line `Notas totales: 3` and the
  exit code is 0

#### Scenario: stats shows relation totals and the per-type breakdown
- **WHEN** the project's documents hold one `apoya` and two `refuta` relations
- **THEN** the `Documentos` panel includes the line `Relaciones totales: 3` and
  the `Por tipo de relación` table lists `refuta` with 2 before `apoya` with 1,
  and the exit code is 0

#### Scenario: stats omits the relation table when there are none
- **WHEN** no document holds any relation
- **THEN** the `Documentos` panel includes `Relaciones totales: 0` and no
  `Por tipo de relación` table, and the exit code is 0

#### Scenario: stats always shows the criteria count
- **WHEN** the project holds no criterion documents
- **THEN** the `Documentos` panel includes the line `Criterios: 0` and no
  `Por nivel de criterio` table, and the exit code is 0

#### Scenario: stats shows the per-level criteria table
- **WHEN** the project holds two `obligacion` and one `preferencia` criterion
- **THEN** the `Documentos` panel includes `Criterios: 3` and a
  `Por nivel de criterio` table listing every observed level with its count,
  ordered by level ascending, and the exit code is 0

#### Scenario: stats always shows the expired count
- **WHEN** the project holds no expired document
- **THEN** the `Documentos` panel includes the line `Vencidos: 0` and no
  `Por nivel de confianza` table, and the exit code is 0

#### Scenario: stats shows the confidence table for expired documents
- **WHEN** the project holds two expired documents with `nivel_confianza`
  `alto` and `medio` and one expired without `nivel_confianza`
- **THEN** the `Documentos` panel includes `Vencidos: 3` and a
  `Por nivel de confianza` table listing `alto`, `medio` and `sin_verificar`,
  ordered by level ascending, and the exit code is 0

#### Scenario: a missing glossary warns without failing
- **WHEN** `_meta/glosario.md` does not exist
- **THEN** the yellow warning about `_meta/glosario.md` is printed, `Perfiles`
  is still shown, and the exit code is 0

#### Scenario: an uninitialized project fails clearly
- **WHEN** neither `00_inbox/` nor `10_docs/` exists
- **THEN** a red error tells the user to run `oc init` and the exit code is 2

#### Scenario: an empty project reports zeros
- **WHEN** the project directories exist but contain no documents
- **THEN** the panels render with zero counts, no traceback, and the exit code
  is 0

### Requirement: the CLI MUST expose a note command
`oc note` MUST append a note to a document without reading `config.yaml` and
without any LLM call, delegating persistence to
`core.query.añadir_nota(Path.cwd(), documento, contenido)`. The command MUST
accept an optional positional `documento`, an optional positional `contenido`
and an option `--file <ruta>`. When `documento` is omitted it MUST be
obtained with `Prompt.ask("Documento:")`. The note content MUST be resolved
with this precedence: the UTF-8 text of `--file`, else the `contenido`
argument, else `Prompt.ask("Nota:")`. Content that is empty or
whitespace-only MUST be a red execution error with exit code 2 and MUST NOT
modify any file. On success the command MUST print `Nota añadida a
<documento>` (with `<documento>` as given on the command line or typed at the
prompt) and exit 0. An unreadable `--file`, an unknown document and an
uninitialized project MUST surface as red errors with exit code 2 (the usual
`oc init` message when the project is missing), with no traceback. Notes MUST
accumulate across invocations in the order they are added.

#### Scenario: note with arguments appends and confirms
- **WHEN** `oc note mi-doc "revisar página 12"` runs in an initialized project where `mi-doc` exists
- **THEN** the document's frontmatter gains one note, `Nota añadida a mi-doc` is printed and the exit code is 0

#### Scenario: note without arguments prompts for document and content
- **WHEN** `oc note` runs and the user types `mi-doc` at `Documento:` and `revisar página 12` at `Nota:`
- **THEN** both prompts appear, the note is appended and the exit code is 0

#### Scenario: note with only a document prompts for the content
- **WHEN** `oc note mi-doc` runs and the user types `revisar página 12` at the `Nota:` prompt
- **THEN** the note is appended and the exit code is 0

#### Scenario: --file supplies the content
- **WHEN** `oc note mi-doc --file anotacion.txt` runs and the file contains `revisar página 12`
- **THEN** the stored note content is `revisar página 12` and the exit code is 0

#### Scenario: blank content fails without writing
- **WHEN** `oc note mi-doc "   "` runs
- **THEN** a red error is shown, the document's `notas` list is unchanged and the exit code is 2

#### Scenario: unknown document fails clearly
- **WHEN** `oc note inexistente "algo"` runs in an initialized project
- **THEN** a red error names the document, no file is modified and the exit code is 2

#### Scenario: an uninitialized project fails clearly
- **WHEN** neither `00_inbox/` nor `10_docs/` exists
- **THEN** a red error tells the user to run `oc init` and the exit code is 2

#### Scenario: notes accumulate in order
- **WHEN** `oc note mi-doc "primera"` runs and then `oc note mi-doc "segunda"`
- **THEN** both invocations exit 0 and the document stores the two notes in that order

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

### Requirement: the CLI MUST expose a generate quotes command
`oc generate quotes <consulta>` MUST be a subcommand of `oc generate` with the
single positional argument `consulta` and the options `--book`, `--topic` and
`--output <ruta>`, and MUST NOT perform any quote text logic itself: it MUST
delegate extraction to `core.generation.quotes`. `--book` and `--topic` MUST
be mutually exclusive (passing both raises `ValueError` and exits with code
2). With `--book` the command MUST resolve `consulta` as a document (exact
slug match of the normalized consulta against a document title or id first,
then an accent- and case-insensitive substring match of at least 3 normalized
characters against titles, first in route order) and MUST exit with code 2
and a red error when no document matches. With `--topic` the command MUST
always use topic mode. Without either flag it MUST try the book resolution
first and fall back to topic mode when nothing matches. The command MUST
require a valid project (the usual `oc init` error and exit code 2 when
`00_inbox/` and `10_docs/` are missing) and MUST load `config.yaml` (exit
code 2 when missing); LLM failures MUST surface as a red error with exit code
2. The artifact MUST be written to `_meta/citas/<slug>.md` where `slug` is
`slugificar(consulta)`, or to the `--output` path (creating parent
directories) when given, with YAML frontmatter containing `tema` (the
consulta), `tipo: citas`, `fecha` (ISO-8601 UTC) and, in book mode only,
`documento_origen` (the document title), followed by a `# Citas: <consulta>`
heading, a generated-at line and one blockquoted quote per verified `Cita`
with a `— [titulo](relative-path) (id)` attribution link computed from the
artifact's directory. On success the command MUST print the green message
`✓ N citas verificadas guardadas en <ruta>` naming the actual destination
path. When no quote verifies, it MUST print the yellow message
`No se encontraron citas verificables sobre '<consulta>'`, MUST NOT write any
file and MUST exit with code 0.

#### Scenario: a book title is detected automatically
- **WHEN** the knowledge base has a document titled `La acción humana` and the command runs `oc generate quotes "acción humana"` without flags
- **THEN** book mode is used, the artifact is written to `_meta/citas/accion-humana.md` and the confirmation message names that path

#### Scenario: a non-title consulta falls back to topic mode
- **WHEN** no document title or id matches the consulta
- **THEN** topic mode runs over all documents and the artifact records the tema in its frontmatter

#### Scenario: --topic overrides a matching book title
- **WHEN** the consulta matches a document title and `--topic` is passed
- **THEN** topic mode runs and no `documento_origen` appears in the frontmatter

#### Scenario: --book fails clearly when nothing matches
- **WHEN** `--book` is passed and no document matches the consulta
- **THEN** a red error is shown and the exit code is 2

#### Scenario: --book and --topic are mutually exclusive
- **WHEN** both flags are passed together
- **THEN** the command fails with a red error and exit code 2

#### Scenario: --output writes to the given path
- **WHEN** `--output notas/citas.md` is passed and quotes are verified
- **THEN** the file is created at that path (parent directories included) and the confirmation message names it

#### Scenario: no verifiable quotes writes nothing
- **WHEN** extraction returns no verified quote for the consulta
- **THEN** the yellow no-quotes message is shown, no file is created and the exit code is 0

#### Scenario: an uninitialized project fails with oc init
- **WHEN** neither `00_inbox/` nor `10_docs/` exists
- **THEN** a red error tells the user to run `oc init` and the exit code is 2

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

### Requirement: the CLI MUST expose a link command
`oc link <origen> <destino> --tipo <tipo> [--nota <texto>]` MUST create an
explicit typed relation between two documents without reading `config.yaml` and
without any LLM call, delegating resolution and persistence to
`core.query.añadir_relacion(Path.cwd(), ...)`; both documents MUST resolve by
exact id or file stem, `--tipo` MUST be required and `--nota` optional. A
missing project MUST exit with code 2 (the `oc init` red error). An unknown
destination, a self-link (origen resolving to the same document as destino) and
a `--tipo` outside the canonical set MUST each exit with code 2 through the red
error, the type error MUST list the seven allowed types, and no file MUST be
modified in any of these cases. When the identical relation (same destino and
tipo) already exists on the origin the command MUST print the yellow message
`La relación ya existe` and exit 0 without writing. On success it MUST print the
green message `✓ Relación <tipo> creada: <origen> → <destino>` — with the
arguments as typed by the user — and exit 0. The command MUST NOT create,
rename or delete any document.

#### Scenario: a typed link is created between two documents
- **WHEN** `oc link mi-doc otro-doc --tipo apoya` runs with both documents present
- **THEN** the origin's frontmatter gains the relation, the green `✓ Relación apoya creada: mi-doc → otro-doc` message is printed and the exit code is 0

#### Scenario: an unknown destination fails with exit 2
- **WHEN** the destination document does not exist
- **THEN** a red error names the missing document, no file is modified and the exit code is 2

#### Scenario: an invalid type lists the allowed values
- **WHEN** `--tipo relacio` is outside the canonical set
- **THEN** a red error lists `refuta`, `apoya`, `amplia`, `cita`, `contrasta`, `influye` and `depende_de`, and the exit code is 2

#### Scenario: a self-link fails with exit 2
- **WHEN** origen and destino resolve to the same document
- **THEN** a red error explains that a document cannot link to itself and the exit code is 2

#### Scenario: an existing relation warns in yellow
- **WHEN** the identical relation already exists on the origin
- **THEN** the yellow `La relación ya existe` message is shown, the file is not modified and the exit code is 0

#### Scenario: an uninitialized project fails with oc init
- **WHEN** neither `00_inbox/` nor `10_docs/` exists
- **THEN** a red error tells the user to run `oc init` and the exit code is 2

#### Scenario: --nota is persisted
- **WHEN** `--nota "ver en cap. 4"` is passed
- **THEN** the stored relation carries that nota in the origin frontmatter and the exit code is 0

#### Scenario: link runs without config.yaml or an LLM
- **WHEN** the project has documents but no `config.yaml`
- **THEN** the relation is created, no config is read and the exit code is 0

### Requirement: the CLI MUST expose an analyze-relations command
`oc analyze-relations [--min-confianza <float>] [--output <ruta>] [--candidates] [--candidates-file <ruta>]` MUST take no
positional arguments; it MUST read `config.yaml` (`load_config`)
and build the provider with `crear_llm`, MUST delegate the whole analysis to
`core.generation.relations.analizar_relaciones(Path.cwd(), llm,
min_confianza=..., candidatos=..., progreso=...)` and MUST NOT create, modify
or delete any document.

Without `--candidates` it MUST call `analizar_relaciones` with `candidatos=None`
exactly as before (a single whole-library LLM call). With `--candidates` it
MUST read the candidate list from `_meta/candidates.json`, or from the path
given with `--candidates-file <ruta>` — which enables candidate mode on its
own and takes precedence when both flags are passed. That file MUST be a UTF-8
JSON array of objects with the keys `origen`, `destino` and `señales` as
written by `oc detect-candidates`, parsed into `ParCandidato` records; a
missing file MUST exit 2 through a red error naming the path and telling the
user to run `oc detect-candidates` first, and a malformed file MUST exit 2
through a red error. In candidate mode the parsed list MUST be passed to
`analizar_relaciones` together with a `progreso` callback that prints one line
`Analizando candidato <i>/<n>...` before each candidate is analysed. An empty
candidates file MUST result in zero LLM calls and fall through to the yellow
no-proposals message with exit 0.

A missing project MUST exit 2 through the red `oc init` error; a missing or
invalid `config.yaml`, an `--min-confianza` outside `[0.0, 1.0]`, an LLM
provider failure and an unparseable LLM answer MUST each exit 2 through a red
error (provider failures wrapped as `Fallo al analizar relaciones: ...`). On a
run with proposals and no `--output` it MUST render a Rich table with the
columns `Origen`, `Destino`, `Tipo`, `Confianza` (two decimals) and
`Justificación` and exit 0. With `--output <ruta>` it MUST instead write a
UTF-8 JSON array of objects with the fields `origen`, `destino`, `tipo`,
`justificacion` and `confianza` (`ensure_ascii=false`, indent 2), print a green
confirmation naming the file and exit 0. When no proposal survives the filters
it MUST print the yellow message `No se encontraron relaciones con confianza
>= <umbral>` (the effective threshold) and exit 0; with `--output` the file is
still written (containing `[]`) before the confirmation.

#### Scenario: proposals render as a table
- **WHEN** the analysis returns two proposals and no `--output` is given
- **THEN** a table with the five columns is shown and the exit code is 0

#### Scenario: --output writes the JSON file
- **WHEN** `--output propuestas.json` is passed
- **THEN** the file contains the JSON array with the five fields, a green confirmation names it and the exit code is 0 (the table is not shown)

#### Scenario: no surviving proposals warns in yellow
- **WHEN** every proposal is filtered out (or the LLM returns none)
- **THEN** the yellow `No se encontraron relaciones con confianza >= 0.7` message is shown and the exit code is 0

#### Scenario: no proposals with --output still writes the file
- **WHEN** nothing survives and `--output` is given
- **THEN** the file contains `[]`, the yellow message and the green confirmation are shown and the exit code is 0

#### Scenario: an uninitialized project fails with oc init
- **WHEN** neither `00_inbox/` nor `10_docs/` exists
- **THEN** a red error tells the user to run `oc init` and the exit code is 2

#### Scenario: an invalid threshold fails with exit 2
- **WHEN** `--min-confianza 1.5` is passed
- **THEN** a red error explains the valid range and the exit code is 2

#### Scenario: a missing config.yaml fails with exit 2
- **WHEN** `config.yaml` does not exist
- **THEN** a red error mentions `oc init` and `oc setup` and the exit code is 2

#### Scenario: no document is ever modified
- **WHEN** the command runs successfully
- **THEN** every file under `00_inbox/` and `10_docs/` is byte-identical afterwards

#### Scenario: --candidates reads the default file
- **WHEN** `_meta/candidates.json` holds one pair and `--candidates` is passed
- **THEN** the proposal comes from that pair and the output contains `Analizando candidato 1/1`

#### Scenario: --candidates-file reads a custom path
- **WHEN** `--candidates-file otro.json` is passed without `--candidates`
- **THEN** candidate mode runs using that file

#### Scenario: a missing candidates file fails with exit 2
- **WHEN** `--candidates` is passed and `_meta/candidates.json` does not exist
- **THEN** a red error names the path and mentions `oc detect-candidates`, and the exit code is 2

#### Scenario: a malformed candidates file fails with exit 2
- **WHEN** the candidates file is not valid JSON or lacks `origen`/`destino`/`señales`
- **THEN** a red error explains the problem and the exit code is 2

#### Scenario: progress is displayed for each candidate
- **WHEN** the candidates file holds two pairs
- **THEN** the output contains `Analizando candidato 1/2` and `Analizando candidato 2/2`

#### Scenario: an empty candidates file warns without LLM calls
- **WHEN** the candidates file contains `[]`
- **THEN** the yellow no-proposals message is shown, no LLM call is made and the exit code is 0

#### Scenario: --candidates combines with --output
- **WHEN** `--candidates --output propuestas.json` is passed
- **THEN** the proposals from the candidate pairs are written to the file and the exit code is 0

### Requirement: the CLI MUST expose a detect-candidates command
`oc detect-candidates [--output <ruta>]` MUST take no positional arguments,
MUST NOT read `config.yaml` and MUST NOT call any LLM; it MUST delegate to
`core.query.detectar_candidatos(Path.cwd())` and MUST only write the JSON
output file. The default output path is `_meta/candidates.json`;
`--output <ruta>` overrides it and the parent directory MUST be created when
missing. The file MUST be a UTF-8 JSON array (`ensure_ascii=false`, indent 2)
of objects with the keys `origen`, `destino` and `señales` (the nested signal
object with its fixed key order). With at least one candidate the command MUST
print the green message `✓ N candidatos detectados y guardados en <ruta>`
(the path as typed by the user, `_meta/candidates.json` by default) and exit
0. With zero candidates it MUST print the yellow message
`No se encontraron candidatos` and exit 0 without creating or touching any
file. A missing project MUST exit 2 through the red `oc init` error, and no
document under `00_inbox/` or `10_docs/` MUST ever be modified.

#### Scenario: candidates are written to the default path
- **WHEN** the project holds a candidate pair and no `--output` is given
- **THEN** `_meta/candidates.json` contains the JSON array, the green
  `✓ 1 candidatos detectados y guardados en _meta/candidates.json` message is
  shown and the exit code is 0

#### Scenario: --output writes to a custom path
- **WHEN** `--output salida/candidatos.json` is given (parent missing)
- **THEN** the parent directory is created, the file is written there and the
  green message names that path

#### Scenario: no candidates warns in yellow without writing
- **WHEN** detection returns no pairs
- **THEN** the yellow `No se encontraron candidatos` message is shown, no file
  is created or modified and the exit code is 0

#### Scenario: an uninitialized project fails with oc init
- **WHEN** neither `00_inbox/` nor `10_docs/` exists
- **THEN** a red error tells the user to run `oc init` and the exit code is 2

#### Scenario: the command runs without config.yaml or an LLM
- **WHEN** the project has documents but no `config.yaml`
- **THEN** the candidates file is written and the exit code is 0

#### Scenario: documents are never modified
- **WHEN** the command runs successfully
- **THEN** every file under `00_inbox/` and `10_docs/` is byte-identical

### Requirement: the CLI MUST expose a review-relations command
`oc review-relations [ruta]` MUST take one optional positional argument — the
path to a proposals JSON file, defaulting to `propuestas.json` in the working
directory — MUST NOT read `config.yaml` and MUST NOT make any LLM call. It MUST
first check the project and, when neither `00_inbox/` nor `10_docs/` exists,
MUST exit 2 through the red `oc init` error before touching the file. A
missing file MUST exit 2 through a red error naming the path, and a malformed
file MUST exit 2 through a red error as well; malformed means invalid UTF-8
JSON, a top-level value that is not an array, or an element that is not an
object with the string keys `origen`, `destino`, `tipo` and `justificacion`
and a numeric `confianza`.

An empty array MUST print the yellow message `No hay propuestas que revisar`
and exit 0 without modifying any file. Otherwise the command MUST process the
proposals in file order and, for each one, render a Rich panel showing
`origen → destino`, the `tipo`, the `confianza` with two decimals and the full
`justificacion`, then ask with `Prompt.ask` restricted to the choices `a`, `p`,
`r` and `s`:

- `a` Aceptar: create the relation with
  `añadir_relacion(Path.cwd(), origen, destino, tipo, nota=justificacion,
  origen_relacion="ia", estado_relacion="verificado")`;
- `p` Guardar como propuesta: the same call with
  `estado_relacion="propuesto"`;
- `r` Rechazar: write nothing and continue with the next proposal;
- `s` Salir: end the traversal keeping everything already decided.

When `añadir_relacion` returns `False` (the identical relation already exists
on the origin) the command MUST print a yellow warning naming the pair and
count it as `ya existente` without failing and without counting it as accepted
or saved. Any `FileNotFoundError` or `ValueError` raised by the write (unknown
document, self-link, invalid `tipo`) MUST surface as the usual red error with
exit code 2. After the last proposal, or on `s`, the command MUST print the
green summary `✓ N aceptadas, M guardadas como propuesta, K rechazadas, J ya
existentes` — labels always plural — and exit 0. Only the frontmatter of the
origins of accepted or saved relations MUST be modified; every other file MUST
remain byte-identical.

#### Scenario: accepting writes a verified AI relation
- **WHEN** the proposals file holds one proposal and the user answers `a`
- **THEN** the origin document gains a relation with origen `ia`, estado `verificado` and nota equal to the proposal's `justificacion`, the green summary shows `1 aceptadas` and the exit code is 0

#### Scenario: saving parks the relation as a proposal
- **WHEN** the user answers `p` for a proposal
- **THEN** the stored relation has estado `propuesto` (and origen `ia`), the summary counts it as guardadas and the exit code is 0

#### Scenario: rejecting writes nothing
- **WHEN** the user answers `r` for a proposal
- **THEN** no file is modified, the summary counts it as rechazadas and the exit code is 0

#### Scenario: an existing relation counts as already present
- **WHEN** the origin already holds the same destino and tipo and the user answers `a`
- **THEN** a yellow warning names the pair, the summary counts it among the ya existentes, no second entry is written and the exit code is 0

#### Scenario: a missing proposals file fails with exit 2
- **WHEN** the given path (or the default `propuestas.json`) does not exist
- **THEN** a red error names the path and the exit code is 2

#### Scenario: a malformed proposals file fails with exit 2
- **WHEN** the file is not valid JSON, is not an array, or an element lacks one of the five keys or has a non-numeric `confianza`
- **THEN** a red error explains the problem and the exit code is 2

#### Scenario: an empty proposals file warns and exits 0
- **WHEN** the file contains `[]`
- **THEN** the yellow `No hay propuestas que revisar` message is shown, no file is modified and the exit code is 0

#### Scenario: salir keeps the decisions already made
- **WHEN** the user answers `a` for the first proposal and `s` for the second
- **THEN** only the first relation is written, the green summary counts just it, and the exit code is 0

#### Scenario: an uninitialized project fails with oc init
- **WHEN** neither `00_inbox/` nor `10_docs/` exists
- **THEN** the red `oc init` error is shown before the proposals file is read and the exit code is 2

#### Scenario: the command runs without config.yaml or an LLM
- **WHEN** the project has no `config.yaml`
- **THEN** the review completes normally and the exit code is 0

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

### Requirement: the CLI MUST expose a generate criterion command
`oc generate criterion <titulo> --nivel <nivel> [--ambito <texto>] [--descripcion <texto>]` MUST be a subcommand of `oc generate` with a single
positional argument `titulo` and the required option `--nivel`, MUST NOT read
`config.yaml` and MUST NOT call any LLM (a deterministic scaffold: it delegates
to `core.generation.criterion.crear_criterio(Path.cwd(), ...)`). A `--nivel`
outside `("preferencia", "obligacion", "restriccion", "excepcion")` MUST exit 2
with a red error listing the four levels before touching the filesystem. A
missing project MUST exit 2 through the red `oc init` error. When a document with
the resulting id already exists the command MUST exit 2 through the red
`ValueError` and MUST NOT write anything. On success it MUST print the green
message `✓ Criterio '<id>' creado en <ruta>` naming the written path and exit 0.

#### Scenario: a criterion is created in the inbox
- **WHEN** `oc generate criterion "Preferir fuentes primarias" --nivel preferencia --ambito personal` runs in an initialized project
- **THEN** `00_inbox/preferir-fuentes-primarias.md` exists with `tipo: criterio`, the green message names that path and the exit code is 0

#### Scenario: an invalid level lists the four values
- **WHEN** `--nivel vital` is passed
- **THEN** a red error lists `preferencia`, `obligacion`, `restriccion` and `excepcion`, no file is written and the exit code is 2

#### Scenario: a duplicate id exits 2 without writing
- **WHEN** the title resolves to an existing document id
- **THEN** a red error names the existing id, the file is byte-identical and the exit code is 2

#### Scenario: an uninitialized project fails with oc init
- **WHEN** neither `00_inbox/` nor `10_docs/` exists
- **THEN** the red `oc init` error is shown and the exit code is 2

#### Scenario: the description lands in the body
- **WHEN** `--descripcion "Cito siempre que pueda."` is passed
- **THEN** the text appears as the first paragraph of the level section in the written file

#### Scenario: generate criterion runs without config.yaml or an LLM
- **WHEN** the project has no `config.yaml`
- **THEN** the criterion is created and the exit code is 0

### Requirement: the CLI MUST expose a check-vigencia command
`oc check-vigencia [--dias N] [--caducados]` MUST be a subcommand that MUST
NOT call any LLM and MUST NOT read `config.yaml`. With no flags it MUST
delegate to `documentos_vencidos(Path.cwd(), dias_max=N or 180)`; with
`--caducados` it MUST delegate to `vigencia_caducada(Path.cwd())` instead
(`--dias` is ignored in that mode). A missing project MUST exit 2 through the
red `oc init` error. With no expired documents it MUST print the green
message `✓ No hay documentos vencidos` and exit 0. Otherwise it MUST render a
Rich table with the columns `ID`, `Título`, `Días`, `Confianza` and
`Verificado por` (rendering `-` for `None` values) plus the yellow summary
`Aviso: N documentos vencidos`, and exit 0.

#### Scenario: the default threshold filters the fixture
- **WHEN** the fixture holds one document verified today, one 200 days ago and one without fecha_verificacion, and `oc check-vigencia` runs
- **THEN** the table shows only the 200-day row with its confidence and verifier, the yellow `Aviso: 1 documentos vencidos` appears and the exit code is 0

#### Scenario: a custom threshold changes the cut
- **WHEN** `oc check-vigencia --dias 365` runs on the same fixture
- **THEN** the green `✓ No hay documentos vencidos` message is shown and the exit code is 0

#### Scenario: --caducados lists only expired caduca_en
- **WHEN** one document has `caduca_en` in the past and another in the future, and `--caducados` is passed
- **THEN** only the past one is listed

#### Scenario: the command runs without config.yaml or an LLM
- **WHEN** the project has no `config.yaml`
- **THEN** the table renders and the exit code is 0

#### Scenario: an uninitialized project fails with oc init
- **WHEN** neither `00_inbox/` nor `10_docs/` exists
- **THEN** the red `oc init` error is shown and the exit code is 2

### Requirement: the CLI MUST expose a verify command
`oc verify <documento> [--fuente URL] [--confianza alto|medio|bajo] [--caduca-en YYYY-MM-DD] [--verificador slug]` MUST be a subcommand that MUST NOT
call any LLM and MUST delegate the update to
`core.query.actualizar_vigencia`. It MUST parse `--caduca-en` as a calendar
date stored as the end of that UTC day (23:59:59), exiting 2 with a red error
when the value is not a valid `YYYY-MM-DD` date. `--confianza` MUST default to
`medio` and MUST accept only `alto`, `medio` and `bajo` (exit 2 listing the
three otherwise). `--verificador` MUST default to the slug of the `curador`
field of `config.yaml` when that config exists and defines a non-empty slug,
and to `manual` otherwise (a missing or unreadable config MUST NOT fail the
command). A missing project or an unknown document MUST exit 2 through the red
errors. On success it MUST print the green message `✓ Documento '<id>'
verificado (confianza: <nivel_confianza>)` and exit 0, with the Markdown body
byte-identical.

#### Scenario: verify updates the document
- **WHEN** `oc verify alfa --confianza alto --fuente https://ejemplo.org` runs on an existing document
- **THEN** its frontmatter gains the current UTC `fecha_verificacion`, `estado: vigente`, `nivel_confianza: alto` and the fuente, the body is byte-identical, the green message names `alfa` and the exit code is 0

#### Scenario: defaults are medio and manual without a config
- **WHEN** `oc verify alfa` runs in a project without `config.yaml`
- **THEN** `nivel_confianza` is `medio`, `verificado_por` is `manual` and the exit code is 0

#### Scenario: the curator slug comes from config
- **WHEN** `config.yaml` defines `curador: "Luis"` and `--verificador` is not passed
- **THEN** `verificado_por` is `luis`

#### Scenario: an invalid confianza exits 2 without writing
- **WHEN** `--confianza altisimo` is passed
- **THEN** a red error lists `alto`, `medio` and `bajo`, no file is modified and the exit code is 2

#### Scenario: an invalid --caduca-en exits 2
- **WHEN** `--caduca-en 2026-13-45` is passed
- **THEN** a red error explains the `YYYY-MM-DD` format and the exit code is 2

#### Scenario: unknown document or missing project fails
- **WHEN** the document does not exist, or neither `00_inbox/` nor `10_docs/` exists
- **THEN** the red error is shown and the exit code is 2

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

### Requirement: ingest pdf MUST accept multiple paths and quarantine failed files
`ingest pdf` MUST accept one or more paths (`rutas`). Each path that is a
directory MUST be expanded to its `*.pdf` files in deterministic order; each
path that is a file MUST be processed as given. When exactly one file path is
given, the command MUST keep the single-file behaviour (panel summary with ID,
title and hash). In batch mode every file MUST be processed independently: a
failure during conversion or metadata extraction MUST print a yellow warning
`⚠️ Falló <nombre>: <mensaje>`, MUST move the original file to
`raw/failed/<nombre>` (creating the directory if needed, adding a numeric suffix
on collision so no previously quarantined file is lost) and MUST continue with
the next file. The `<mensaje>` MUST be the underlying conversion or metadata
error raised by `core/ingestion` (for example a `ValueError` describing the
failed PDF); the command MUST NOT surface an internal implementation error such
as an `AttributeError`, and every path used for naming or moving MUST be handled
as a `Path`. When the path does not exist in batch mode, the warning MUST be
shown without attempting to move it. At the end, if any file was quarantined,
the command MUST report `N archivos movidos a raw/failed/ para revisión
manual.` in yellow. The exit code MUST be 1 when any file failed and 0 when
every file succeeds. The command MUST NOT abort the batch on a single failure.

#### Scenario: multiple paths ingest every PDF
- **WHEN** `ingest pdf` runs with two file paths and a working provider
- **THEN** two documents are written to `00_inbox/`, the final table lists both
  IDs and titles, and the exit code is 0

#### Scenario: a failing file is quarantined and the batch continues
- **WHEN** one file in a batch fails during conversion or metadata extraction
- **THEN** a yellow warning names the file and its error, the original file is
  moved to `raw/failed/<nombre>`, the other files are still ingested, and the
  exit code is 1

#### Scenario: the warning shows the real conversion error
- **WHEN** one file in a batch fails because `convertir_pdf` raises a
  `ValueError` describing the PDF
- **THEN** the yellow warning contains that `ValueError` message (never
  `'str' object has no attribute 'name'`), the file is moved to
  `raw/failed/<nombre>`, the other files are ingested, and the exit code is 1

#### Scenario: quarantine is reported in the summary
- **WHEN** two files in a batch fail and are quarantined
- **THEN** the output contains `2 archivos movidos a raw/failed/ para revisión
  manual.` and the exit code is 1

#### Scenario: an existing quarantined file is not overwritten
- **WHEN** `raw/failed/` already contains a file with the failing file's name
- **THEN** the new original is moved with a numeric suffix and the previous file
  is kept

#### Scenario: single-file behaviour is preserved
- **WHEN** `ingest pdf` receives exactly one path that is not a directory
- **THEN** it behaves exactly as before (panel summary with ID, title and hash)
  and a failure is still a red error with exit code 2 without moving the file

#### Scenario: empty expansion is an execution error
- **WHEN** every given path is a directory without `*.pdf` files
- **THEN** a clear error message is shown and the exit code is 2

### Requirement: the CLI MUST expose a merge-profiles command
`oc merge-profiles [--apply]` MUST scan `_meta/perfiles/*.md` in deterministic
order, detect groups of duplicated author profiles (two profiles are duplicates
when the normalized entity of one equals the normalized entity or any
normalized variant of the other, in both directions, using the shared
`normalizar_autor` normalization) and, in its default mode, MUST NOT modify any
file: it MUST render a Rich table with the columns `Perfil A`, `Perfil B` and
`Acción`, where every row proposes keeping the primary profile and deleting one
secondary, and it MUST exit 1 when merges are proposed and not applied. The
primary profile of a group MUST be the file with the longest slug (the most
specific one), ties broken by the largest body content. With `--apply` the
command MUST write the merged profile (primary body preserved, union of the
frontmatter `variantes` and `obras` lists, combined `Referencias`), delete every
secondary file, print `Fusiones aplicadas: N · Archivos eliminados: M` and exit
0. A profile whose frontmatter cannot be parsed or whose `entidad` is empty MUST
be skipped with a yellow warning without aborting the command. When `_meta/`
does not exist the command MUST fail with a red error suggesting `oc init` and
exit 2; when `_meta/perfiles` contains no `*.md` files it MUST report a yellow
message and exit 0. The command MUST NOT read `config.yaml` nor use an LLM.

#### Scenario: the default mode proposes merges without touching files
- **WHEN** `oc merge-profiles` runs on a project with duplicate profiles
- **THEN** the table lists the proposed merges and every profile file is still
  on disk, and the exit code is 1

#### Scenario: duplicates are found through declared variants
- **WHEN** `_meta/perfiles/` holds `mises.md` (entity `Mises`) and
  `ludwig-von-mises.md` (entity `Ludwig von Mises`, variant `Mises`)
- **THEN** exactly one merge group is proposed for both profiles

#### Scenario: --apply merges and deletes the secondary
- **WHEN** `oc merge-profiles --apply` runs on a duplicate group
- **THEN** the primary file is rewritten with the merged content, the secondary
  file is deleted, the summary `Fusiones aplicadas: 1 · Archivos eliminados: 1`
  is printed and the exit code is 0

#### Scenario: the primary is the longest slug
- **WHEN** a group contains `mises.md` and `ludwig-von-mises.md`
- **THEN** the primary is `ludwig-von-mises.md` and the secondary
  `mises.md` is the one deleted

#### Scenario: no duplicates exit 0
- **WHEN** every profile has a distinct normalized entity and no matching
  variants
- **THEN** the command reports that there are no duplicates and exits 0

#### Scenario: a malformed profile is skipped
- **WHEN** one profile has broken frontmatter or an empty `entidad`
- **THEN** a yellow warning names the file, the remaining profiles are still
  analyzed and the command does not abort

#### Scenario: a missing project is an execution error
- **WHEN** `_meta/` does not exist
- **THEN** a red error suggesting `oc init` is shown and the exit code is 2

#### Scenario: an empty profiles directory exits 0
- **WHEN** `_meta/perfiles/` exists but contains no `*.md` files
- **THEN** a yellow message is shown and the exit code is 0

#### Scenario: a group of three merges into one primary
- **WHEN** three profiles belong to the same connected group
- **THEN** the table shows the primary with the two secondaries and `--apply`
  leaves a single merged file

#### Scenario: a merge does not need config.yaml
- **WHEN** `oc merge-profiles` runs in a project without `config.yaml`
- **THEN** it detects and merges profiles normally

### Requirement: the CLI MUST expose a dedup command
`oc dedup <directorio>` MUST accept a directory, an optional
`--threshold <porcentaje>` (default 85, valid range (0, 100]) and an optional
`--delete`. It MUST detect PDFs whose extracted-text similarity is at or above
the threshold, using SHA-256 byte-identity as a fast path (reported at 100%
without extracting text) and `difflib.SequenceMatcher` with `autojunk=False`
otherwise. The command MUST NOT require an initialized project nor
`config.yaml`, and MUST NOT delete or modify any file in its default mode. In
the default mode it MUST render a Rich table with the columns `Grupo`,
`Archivo 1`, `Archivo 2`, `Similitud` and `Acción recomendada`, and MUST exit 1
when duplicates are found and not removed. With `--delete` it MUST delete every
file in each group except the kept one, where the kept file is the one whose
stem follows the `Autor__Titulo.pdf` convention when exactly one does, and the
alphabetically first otherwise; it MUST print the summary `Eliminados: N
archivos · Conservados: M archivos` and exit 0. PDFs that cannot be read MUST
be skipped with a yellow warning and MUST NOT abort the command. A path that
does not exist or is not a directory, and an out-of-range threshold, MUST fail
with a red error and exit 2. A directory without `*.pdf` files MUST report a
yellow message and exit 0, and no duplicates MUST report a yellow message and
exit 0.

#### Scenario: similar PDFs are reported in the default mode
- **WHEN** a directory holds two PDFs whose extracted texts are at least 85%
  similar and `oc dedup <directorio>` runs
- **THEN** the table shows one group with both file names, their similarity and
  a recommended action, no file is deleted, and the exit code is 1

#### Scenario: no duplicates exit 0
- **WHEN** every PDF in the directory is dissimilar to the others
- **THEN** the command reports that there are no duplicates and exits 0

#### Scenario: --delete keeps the cleanest name
- **WHEN** `oc dedup <directorio> --delete` runs on a group with
  `PracticalAnarchy.pdf` and `Anarquia_Cotidiana.pdf`
- **THEN** `Anarquia_Cotidiana.pdf` is kept, `PracticalAnarchy.pdf` is deleted,
  the summary `Eliminados: 1 archivos · Conservados: 1 archivos` is printed and
  the exit code is 0

#### Scenario: identical bytes are detected by hash
- **WHEN** two files in the directory are byte-for-byte identical
- **THEN** they are reported as a group with 100% similarity without extracting
  their text

#### Scenario: the threshold is respected
- **WHEN** two PDFs are about 70% similar and the command runs with the default
  85% threshold
- **THEN** they do not appear as duplicates

#### Scenario: a missing directory is an execution error
- **WHEN** the given path does not exist
- **THEN** a red error is shown and the exit code is 2

#### Scenario: a non-directory path is an execution error
- **WHEN** the given path points to a file
- **THEN** a red error is shown and the exit code is 2

#### Scenario: a directory without PDFs exits 0
- **WHEN** the directory contains no `*.pdf` files
- **THEN** a yellow message is shown and the exit code is 0

#### Scenario: an unreadable PDF is skipped
- **WHEN** one PDF cannot be read and another one is readable
- **THEN** a yellow warning names the unreadable file, the readable file is
  still compared, and the command does not abort

#### Scenario: an invalid threshold is an execution error
- **WHEN** `--threshold 0` or `--threshold 150` is given
- **THEN** a red error is shown and the exit code is 2

#### Scenario: the command runs without a project
- **WHEN** `oc dedup <directorio>` runs outside an initialized project without
  `config.yaml`
- **THEN** the command detects duplicates normally

### Requirement: the CLI MUST expose an enrich-profiles command
`oc enrich-profiles [--apply]` MUST scan `_meta/perfiles/*.md` in deterministic
order and, for every profile, count the mentions of its `entidad` and declared
`variantes` across every `*.md` document under `00_inbox/` and `10_docs/` using
the shared corpus helpers, then rebuild the profile `## Referencias` section
from those counts. A document with at least one mention MUST get a reference; an
existing reference MUST NOT be duplicated and its counter MUST be refreshed; the
section MUST be ordered by mention count descending. In its default mode the
command MUST NOT modify any file: it MUST print one yellow line per profile with
pending changes — `Perfil <entidad>: se añadirían Y referencias` (singular
`se añadiría 1 referencia`) and/or `Perfil <entidad>: se actualizarían Z
referencias existentes` (singular `se actualizaría 1 referencia existente`) —
then the hint `Para aplicar: oc enrich-profiles --apply`, and MUST exit 1. When
nothing changes it MUST print a yellow `No hay referencias por añadir o
actualizar.` and exit 0. With `--apply` it MUST write only the profiles whose
content changes, print a green `✓ Perfil <entidad>: Y añadidas · Z
actualizadas` per changed profile and the summary `Referencias actualizadas: N
perfiles · X añadidas · Z actualizadas`, and exit 0; running it again MUST exit
0 without writing. A profile whose frontmatter cannot be parsed or whose
`entidad` is empty MUST be skipped with a yellow `⚠️` warning without aborting
the command, and a document without valid frontmatter MUST be skipped with a
yellow `Omitido:` warning. When `_meta/` does not exist the command MUST fail
with a red error suggesting `oc init` and exit 2; when `_meta/perfiles` contains
no `*.md` files it MUST report a yellow message and exit 0. The command MUST NOT
read `config.yaml` nor use an LLM.

#### Scenario: the default mode reports without writing
- **WHEN** `oc enrich-profiles` runs on a project whose profiles miss references
- **THEN** a yellow line per affected profile and the `--apply` hint are printed,
  every profile file is unchanged and the exit code is 1

#### Scenario: --apply writes the references
- **WHEN** `oc enrich-profiles --apply` runs on a profile that misses a mention
- **THEN** the profile gains the reference line, the green summary
  `Referencias actualizadas: 1 perfiles · 1 añadidas · 0 actualizadas` is
  printed and the exit code is 0

#### Scenario: variants are counted
- **WHEN** a profile declares the variant `Mises` and a document only mentions
  `Mises`
- **THEN** that document is added as a reference of the profile

#### Scenario: an existing reference is refreshed without duplication
- **WHEN** the profile already links a document with `· 9 menciones` and the
  recount finds 2
- **THEN** the section keeps a single line for that document with `· 2
  menciones`

#### Scenario: nothing to change exits 0
- **WHEN** every reference of every profile is already up to date
- **THEN** a yellow `No hay referencias por añadir o actualizar.` is printed and
  the exit code is 0

#### Scenario: a missing project is an execution error
- **WHEN** `_meta/` does not exist
- **THEN** a red error suggesting `oc init` is shown and the exit code is 2

#### Scenario: an empty profiles directory exits 0
- **WHEN** `_meta/perfiles/` exists but contains no `*.md` files
- **THEN** a yellow message is shown and the exit code is 0

#### Scenario: a malformed profile is skipped
- **WHEN** one profile has broken frontmatter or an empty `entidad`
- **THEN** a yellow warning names the file, the remaining profiles are still
  enriched and the command does not abort

#### Scenario: a document without frontmatter is skipped
- **WHEN** a `00_inbox/` or `10_docs/` file has no valid frontmatter
- **THEN** an `Omitido:` warning is printed and the file is not counted

#### Scenario: the command runs without config.yaml
- **WHEN** `oc enrich-profiles` runs in a project without `config.yaml`
- **THEN** it counts and updates references normally, with no LLM call

### Requirement: the CLI MUST expose an export profiles command
`oc export profiles [<entidad>...] [--all] [--strip-references] [--output <ruta>]` MUST share the universal layer of author profiles between federated wikis: it MUST NOT read `config.yaml` and MUST NOT make any LLM call. It MUST
require an initialized project (`_meta/` present), failing with the red `oc
init` error and exit 2 otherwise. Selection MUST be explicit: names and
`--all` are mutually exclusive and at least one is required, otherwise the
command MUST fail with a red error and exit 2. With `--all` it MUST select
every `*.md` in `_meta/perfiles/`; with names it MUST resolve each name to
`<slug>.md` via `generar_id` with a fallback to an exact case-insensitive match
of the frontmatter `entidad`, and any unresolved name MUST abort the whole
export with a red `Error: No se encontró el perfil '<nombre>'.` and exit 2
without creating the package. It MUST delegate to
`core.generation.packaging.empaquetar_perfiles(rutas, output, strip_refs)`
which writes a `.tar.gz` containing the selected profiles and a
`manifest.json` with the creation date and the list of included profiles; the
default output is `_export/perfiles.tar.gz`, `--output <ruta>` overrides it and
missing parent directories MUST be created. When `--strip-references` is given,
every packaged profile MUST have its `## Referencias` section emptied and
replaced with the placeholder `_(Las referencias se generarán al ejecutar oc
enrich-profiles en esta wiki)_`, keeping the heading and every other section
byte for byte; without the flag profiles MUST be packaged byte-identical. On
success it MUST print `✓ N perfiles exportados a <ruta>` (appending ` ·
referencias vaciadas` when stripping) and exit 0; with `--all` and no profiles
it MUST print the yellow `No hay perfiles para exportar`, MUST NOT create the
package and MUST exit 0. The source files under `_meta/perfiles/` MUST remain
byte-identical after the command.

#### Scenario: named profiles are packaged to the default path
- **WHEN** `oc export profiles "Ludwig von Mises"` runs in an initialized project
  where that profile exists
- **THEN** `_export/perfiles.tar.gz` exists, contains the profile and a
  `manifest.json` listing it, the green message names `_export/perfiles.tar.gz`,
  and the exit code is 0

#### Scenario: --all packages every profile with a manifest
- **WHEN** `oc export profiles --all` runs with two profiles in `_meta/perfiles/`
- **THEN** the package contains both `.md` files and a `manifest.json` with the
  creation date and both entries, and the exit code is 0

#### Scenario: --strip-references empties only the references section
- **WHEN** `oc export profiles "Ludwig von Mises" --strip-references` runs
- **THEN** the packaged profile keeps `## Resumen`, `## Ideas clave /
  Contribuciones` and `## Obras mencionadas` byte for byte, its `## Referencias`
  contains only the placeholder `_(Las referencias se generarán al ejecutar oc
  enrich-profiles en esta wiki)_`, and the exit code is 0

#### Scenario: an unknown name aborts the export
- **WHEN** `oc export profiles "Entidad Fantasma"` runs
- **THEN** a red error names the entity, no package is created, and the exit
  code is 2

#### Scenario: export requires an explicit selection
- **WHEN** `oc export profiles` runs with no names and no `--all`
- **THEN** a red error asks for entities or `--all` and the exit code is 2

#### Scenario: --all with no profiles exports nothing
- **WHEN** `oc export profiles --all` runs with an empty `_meta/perfiles/`
- **THEN** the yellow message `No hay perfiles para exportar` is printed, no
  package is created, and the exit code is 0

#### Scenario: export requires an initialized project
- **WHEN** `oc export profiles --all` runs without `_meta/`
- **THEN** a red error suggests running `oc init` and the exit code is 2

#### Scenario: export does not require config and leaves sources untouched
- **WHEN** `oc export profiles "Ludwig von Mises"` runs in an initialized
  project without `config.yaml`
- **THEN** the package is written with exit code 0 and every source file in
  `_meta/perfiles/` is byte-identical to before

### Requirement: the CLI MUST expose an import profiles command
`oc import profiles <archivo.tar.gz>` MUST import a package produced by `oc export profiles` into `_meta/perfiles/` without reading `config.yaml` and without any LLM call. It MUST require an initialized project (`_meta/`
present), failing with the red `oc init` error and exit 2 otherwise. It MUST
delegate to `core.generation.packaging.desempaquetar_perfiles(archivo,
destino)` with `destino = _meta/perfiles/`. A missing or unreadable package, a
missing or malformed `manifest.json`, unsafe entries (absolute paths, `..`,
symlinks, duplicates, files other than `*.md` or the manifest) or any profile
that fails to parse MUST abort with a red error and exit 2 before writing
anything. Existing profiles MUST NOT be overwritten: when the destination
exists, only `variantes` (merged with `mergear_variantes`, existing entries
winning) and `obras` (union by `slugificar(titulo)`, the existing entry
winning) are merged into the local profile, while the local body — including
its `## Referencias` — is preserved byte for byte; incoming reference entries
MUST NOT be imported. When the destination does not exist the incoming file is
written as-is. On success it MUST print `✓ Importados: N nuevos · M fusionados`
and exit 0; when every incoming profile is already identical to the local one
it MUST print the yellow `No hay perfiles nuevos que importar.` and exit 0.

#### Scenario: new profiles are written as-is
- **WHEN** `oc import profiles paquete.tar.gz` runs with two profiles absent
  locally
- **THEN** both files exist under `_meta/perfiles/`, the green summary says
  `✓ Importados: 2 nuevos · 0 fusionados`, and the exit code is 0

#### Scenario: an existing profile is merged, not overwritten
- **WHEN** the local `mises.md` has curated `variantes`, `obras` and reference
  lines and the package contains a richer `mises.md`
- **THEN** the local file keeps its body and references byte for byte, gains
  the incoming variantes and obras with local entries winning, the summary says
  `0 nuevos · 1 fusionados`, and the exit code is 0

#### Scenario: an invalid package writes nothing
- **WHEN** the `.tar.gz` has no `manifest.json`
- **THEN** a red error reports the invalid package, no file is created or
  modified under `_meta/perfiles/`, and the exit code is 2

#### Scenario: import requires an initialized project
- **WHEN** `oc import profiles paquete.tar.gz` runs without `_meta/`
- **THEN** a red error suggests running `oc init` and the exit code is 2

#### Scenario: import does not require config
- **WHEN** `oc import profiles paquete.tar.gz` runs in an initialized project
  without `config.yaml`
- **THEN** the profiles are imported and the exit code is 0

#### Scenario: nothing to import reports yellow and exits 0
- **WHEN** every packaged profile is already identical to the local one
- **THEN** the yellow message `No hay perfiles nuevos que importar.` is printed
  and the exit code is 0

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

### Requirement: the CLI MUST expose a discover command
`oc discover <directorio> [--apply]` MUST analyze the Markdown files directly
inside an arbitrary directory with the LLM, detect Autores/Pensadores, Obras
and Conceptos Técnicos, and propose profile creation while NEVER creating
profiles itself. It MUST NOT require an initialized project, but it MUST
require the LLM configuration: a missing `config.yaml` MUST fail with the red
error suggesting `oc setup` and exit 2, and a missing `<directorio>` or a
path that is not a directory MUST fail with a red error and exit 2. Only
`.md` files directly inside `<directorio>` (non-recursive) MAY be analyzed;
other extensions MUST be skipped with a yellow count. Files without valid
frontmatter MUST be skipped with a yellow warning and MUST NOT consume an
LLM call. By default (dry-run) the command MUST NOT write anything: it MUST
print a Rich table with the columns `Archivo`, `Autores`, `Obras` and
`Conceptos`, a yellow hint `Para aplicar: oc discover <directorio> --apply`,
and a pasteable script with one line per detected author of the form
`oc generate profile --skip-existing "<nombre>"`; with detected entities
pending the exit code MUST be 1, when no entity is detected the yellow
message `No se detectaron entidades` MUST be printed with exit 0, and when
the directory holds no `.md` file the yellow message `No hay archivos
Markdown` MUST be printed with exit 0. With `--apply` the command MUST merge
the detected entities into each document's frontmatter `entidades:` list as
a case-insensitive-deduplicated, alphabetically sorted union, MUST preserve
the Markdown body byte for byte, MUST NOT touch `fecha_modificacion` or
`hash_cuerpo`, and MUST NOT rewrite a file when it has nothing new to add
(yellow `sin cambios`). A per-file failure (LLM error, unusable JSON) MUST be
reported as a yellow warning naming the file, MUST NOT abort the batch, and
MUST leave that file untouched. On `--apply` success the command MUST print
the green summary `✓ N documentos actualizados` plus the same pasteable
script; when errors occurred a yellow warning MUST follow and the exit code
MUST be 1, otherwise 0. The command MUST delegate discovery to
`core.discovery` and MUST NOT embed the prompt or the JSON parsing.

#### Scenario: dry-run shows the table and script without writing
- **WHEN** `oc discover 10_docs` runs over two documents whose authors the
  LLM detects as `Ada Lovelace` and `Alan Turing`
- **THEN** a table lists each file with its Autores/Obras/Conceptos, the
  script contains one `oc generate profile --skip-existing "<nombre>"` line
  per author, the yellow apply hint is printed, no file has changed, and the
  exit code is 1

#### Scenario: apply injects entidades preserving the body
- **WHEN** `oc discover 10_docs --apply` runs over a document whose body is
  `Cuerpo exacto.`
- **THEN** the frontmatter gains `entidades:` with the detected names as a
  sorted union, the body is byte-identical to before, `fecha_modificacion`
  and `hash_cuerpo` are unchanged, and the green summary is printed

#### Scenario: a re-run reports no changes
- **WHEN** `oc discover 10_docs --apply` runs again over documents that
  already carry the same entities
- **THEN** no file is rewritten, a yellow `sin cambios`-style message is
  printed, and the exit code is 0

#### Scenario: a missing directory exits 2
- **WHEN** `oc discover noexiste` runs
- **THEN** a red error names the directory and the exit code is 2

#### Scenario: missing config exits 2 suggesting setup
- **WHEN** `oc discover 10_docs` runs in a cwd without `config.yaml`
- **THEN** a red error suggests running `oc setup` and the exit code is 2

#### Scenario: a directory without Markdown reports yellow and exits 0
- **WHEN** `oc discover descargas` runs over a directory holding only `.pdf`
  and `.docx` files
- **THEN** the yellow message `No hay archivos Markdown` is printed, the
  other-extension count is yellow, and the exit code is 0

#### Scenario: a file without frontmatter is skipped with a warning
- **WHEN** `--apply` runs over one `.md` without frontmatter and one valid
  document
- **THEN** the invalid file is reported with a yellow warning and unchanged,
  only the valid document is analyzed and injected, and no LLM call is spent
  on the skipped file

#### Scenario: an LLM failure leaves the file untouched without aborting
- **WHEN** `oc discover 10_docs --apply` runs and the LLM returns unusable
  JSON for one file while another classifies fine
- **THEN** the failing file keeps its original bytes, a yellow warning names
  it, the other file gains `entidades:`, and the exit code is 1

#### Scenario: other extensions are skipped
- **WHEN** `oc discover descargas` runs over a directory holding one `.docx`
  and one `.md`
- **THEN** only the `.md` is analyzed and the `.docx` counts toward the
  yellow skip count

### Requirement: the CLI MUST expose a queue command
The CLI MUST expose an `oc queue` command group with `add`, `list`, and
`process` subcommands that manage a persistent intention queue at
`_meta/queue.md` inside an initialized project. `add` and `list` MUST NOT
require `config.yaml` or an LLM. `process` MUST NOT require `config.yaml` or an
LLM in dry-run mode; `process --apply` MUST require a valid `config.yaml` and
MUST fail with a red message suggesting `oc setup` (exit 2) when it is missing.
`_meta/` and the queue file MUST be created on demand by `add` when the project
is initialized.

`add` MUST accept a positional entity name, `--tipo` (`autor` | `obra` |
`concepto`, default `autor`), optional `--contexto TEXT`, and optional
`--autor TEXT` (valid only when `--tipo obra`, otherwise exit 2). It MUST
append a canonical pending checklist line. If an item with the same type and
the same normalized entity (using the shared author/name normalization used by
profile detection) already exists in state `pendiente` or
`necesita_clarificación`, `add` MUST print a yellow warning, MUST NOT duplicate
the line, and MUST exit 0. If the same entity exists only as `procesado`,
`ya_existe`, or `error`, `add` MUST append a new pending item (re-queue).

`list` MUST render the queue items with their type, entity, state, context, and
result (draft path / candidates / error detail). It MUST show an empty queue as
a yellow "No hay items en la cola." message and exit 0.

`process` MUST be dry-run by default: it MUST list pending items that would be
processed, write nothing, call no LLM, and require no config. When at least one
pending item exists it MUST exit 1; when none exist it MUST print a yellow
message and exit 0. With `--apply` it MUST process only `pendiente` items in
file order, persist state transitions to `_meta/queue.md`, and write validated
drafts under `_meta/queue_drafts/`. Items in `error` MUST NOT be retried
automatically. `--no-input` MUST force non-interactive ambiguity handling; a
non-TTY stdin MUST also be treated as non-interactive. `process` MUST accept
`--no-compliance`, which suppresses the compliance HTML comment in drafts
generated during `--apply`.

Exit codes for `process --apply`: exit 0 when no item ended in `error` (including
runs that produced only `necesita_clarificación` or `ya_existe` outcomes); exit
1 when any item ended in `error`; exit 2 for execution/configuration failures
(missing project/config, malformed queue file, LLM infrastructure unreachable).

#### Scenario: add appends a pending author item
- **WHEN** the user runs `oc queue add "Charles Murray" --tipo autor` in an initialized project
- **THEN** `_meta/queue.md` contains a pending line for `[autor] Charles Murray` and the command exits 0

#### Scenario: add accepts manual-compatible context and obra author
- **WHEN** the user runs `oc queue add "El apogeo del capitalismo" --tipo obra --autor "Werner Sombart" --contexto "edición alemana"`
- **THEN** the appended line serializes the obra, the author metadata, and the context using the canonical `key: value` / ` · ` grammar and the command exits 0

#### Scenario: duplicate pending item is not duplicated
- **WHEN** `oc queue add "Charles Murray" --tipo autor` is run and a pending or `necesita_clarificación` item for the same normalized entity and type already exists
- **THEN** the command prints a yellow warning, does not add a second line, and exits 0

#### Scenario: processed item can be re-queued
- **WHEN** `oc queue add "Charles Murray" --tipo autor` is run and the entity exists only as `procesado` (or `ya_existe`/`error`)
- **THEN** the command appends a new pending item and exits 0

#### Scenario: invalid type or invalid autor flag fails
- **WHEN** the user runs `oc queue add "X" --tipo foo` or passes `--autor` with a non-obra type
- **THEN** the command prints a red error listing/identifying the valid usage and exits 2

#### Scenario: list shows states and context without LLM
- **WHEN** the user runs `oc queue list` on a queue containing pending, clarification, processed, ya_existe, and error items
- **THEN** the output shows each item's type, entity, state, context, and result and the command exits 0 without requiring config or an LLM

#### Scenario: list on an empty queue exits 0
- **WHEN** the user runs `oc queue list` and no queue items exist
- **THEN** the command prints a yellow "No hay items en la cola." message and exits 0

#### Scenario: process dry-run lists pending items without LLM or config
- **WHEN** the user runs `oc queue process` without `--apply` on a queue with pending items
- **THEN** it lists the pending items, writes no files, calls no LLM, does not require `config.yaml`, and exits 1

#### Scenario: process dry-run with no pending items exits 0
- **WHEN** the user runs `oc queue process` without `--apply` and the queue has no pending items
- **THEN** the command prints a yellow message and exits 0

#### Scenario: process apply requires config
- **WHEN** the user runs `oc queue process --apply` and `config.yaml` is missing
- **THEN** the command prints a red error suggesting `oc setup` and exits 2

#### Scenario: apply marks an existing profile as ya_existe without calling the LLM
- **WHEN** `oc queue process --apply` processes a pending item whose entity already exists in `_meta/perfiles/`
- **THEN** the item becomes `ya_existe` with a processed date, no draft is written, no LLM call is made, and the command exits 0 (unless another item ended in `error`)

#### Scenario: apply generates a validated draft and marks processed
- **WHEN** `oc queue process --apply` processes a resolvable pending item whose profile does not exist
- **THEN** it writes `_meta/queue_drafts/<slug>.md` whose frontmatter validates as `PerfilDraft` and whose body contains the compliance HTML comment configured for the run (generic by default; the FJHSB notice when `compliance.framework` is `"fjhsb"`; absent with `--no-compliance`) and the Referencias placeholder, marks the item `procesado` with the draft path, and exits 0

#### Scenario: --no-compliance writes drafts without a compliance notice
- **WHEN** `oc queue process --apply --no-compliance` processes a resolvable pending item
- **THEN** the draft is written without any compliance HTML comment, the item is marked `procesado`, and the command exits 0

#### Scenario: ambiguity prompts in TTY and records clarification non-interactively
- **WHEN** `oc queue process --apply` encounters an ambiguous item
- **THEN** in an interactive TTY without `--no-input` it prompts the user to choose among the proposed candidates and records the chosen/resolved entity; in non-interactive mode or with `--no-input` it marks the item `necesita_clarificación` with the candidates, makes no draft, continues with the next item, and the run exits 0 (unless another item ended in `error`)

#### Scenario: LLM or validation failure saves raw diagnostic and continues
- **WHEN** `oc queue process --apply` receives an unparseable LLM answer or a draft that fails Pydantic validation
- **THEN** it saves the raw/invalid payload under `_meta/queue_drafts/errors/<slug>.md` as diagnostic-only content, marks the item `error` with a detail, continues processing remaining pending items, and exits 1

#### Scenario: infrastructure LLM failure aborts without corrupting pending items
- **WHEN** the LLM call fails due to an unreachable/transport infrastructure error during `oc queue process --apply`
- **THEN** the command reports a red execution error and exits 2, leaving the current item `pendiente` (items already transitioned keep their new state)

#### Scenario: existing draft is never overwritten
- **WHEN** `oc queue process --apply` resolves an item whose target draft path already exists
- **THEN** it prints a yellow warning, does not overwrite the draft, marks the item `procesado` pointing to the existing draft, and continues

#### Scenario: malformed queue line fails with exit 2
- **WHEN** `oc queue add|list|process` reads a `_meta/queue.md` line that does not match the canonical grammar
- **THEN** the command prints a red error that identifies the malformed line and exits 2

#### Scenario: an uninitialized project fails clearly
- **WHEN** the user runs any `oc queue` subcommand outside an initialized project
- **THEN** the command prints a red error suggesting `oc init` and exits 2

### Requirement: the CLI MUST support removing and clearing queue items
The CLI MUST expose `oc queue remove <index>` and `oc queue clear` as
subcommands of the `oc queue` group that edit `_meta/queue.md` inside an
initialized project without requiring `config.yaml` or an LLM. Both commands
MUST NOT touch `_meta/queue_drafts/` or `_meta/perfiles/`.

`list` MUST display a 1-based `#` index column: the index is the row position
of the item in the `list` output, computed in file order over parsed items
(comments and blank lines excluded). `remove` MUST accept that integer index
and delete the corresponding item line; on success it MUST print a green
confirmation naming the removed item (e.g. `✓ Eliminado: [autor] David`) and
exit 0. If the index is not a positive integer or is out of bounds, `remove`
MUST print a red error identifying the invalid index and exit 2. Untouched
lines MUST remain byte-stable.

`clear` MUST require exactly one mode flag: `--all` (remove every item),
`--processed` (remove items in state `procesado` or `ya_existe`), or `--errors`
(remove items in state `error`). With no flag, or with more than one mode flag,
`clear` MUST print a red error listing the valid flags and exit 2. `--processed`
and `--errors` MUST execute without confirmation. When `--all` targets a queue
containing at least one `pendiente` item, `clear` MUST confirm interactively in
a TTY (showing how many pending items would be deleted); declining MUST print a
yellow cancellation message and exit 0 without writing. With `--yes` the
confirmation MUST be skipped. Without a TTY and without `--yes`, `clear --all`
on a queue with pending items MUST print a red error suggesting `--yes` and
exit 2. If no item matches the selected mode, `clear` MUST print a yellow
message and exit 0 without writing. Both commands MUST preserve comments,
blank lines, and the file header byte-stable.

#### Scenario: remove deletes the indexed item and confirms
- **WHEN** `oc queue remove 2` targets the second row shown by `oc queue list`
- **THEN** that item line is deleted, `✓ Eliminado: [autor] David` is printed, and the command exits 0

#### Scenario: remove with an out-of-bounds index fails
- **WHEN** the user runs `oc queue remove 99` on a queue with fewer items
- **THEN** a red error identifying the invalid index is printed and the command exits 2

#### Scenario: remove preserves untouched lines
- **WHEN** `oc queue remove 1` deletes one item among comments and other items
- **THEN** the remaining lines, including comments and the header, remain byte-identical

#### Scenario: list shows a 1-based index usable by remove
- **WHEN** the user runs `oc queue list` on a non-empty queue
- **THEN** each row shows a `#` column with consecutive 1-based indices matching file order

#### Scenario: clear requires an explicit mode flag
- **WHEN** the user runs `oc queue clear` with no flags, or with two mode flags
- **THEN** a red error listing `--all`, `--processed` and `--errors` is printed and the command exits 2

#### Scenario: clear processed removes only terminal cleanup states
- **WHEN** `oc queue clear --processed` runs on a queue with `procesado`, `ya_existe`, and `pendiente` items
- **THEN** only the `procesado` and `ya_existe` lines are removed, the `pendiente` line remains byte-identical, and the command exits 0 without prompting

#### Scenario: clear errors removes only error items
- **WHEN** `oc queue clear --errors` runs on a queue with `error` and `pendiente` items
- **THEN** only the `error` lines are removed and the command exits 0

#### Scenario: clear all confirms before deleting pending items
- **WHEN** `oc queue clear --all` runs in a TTY on a queue containing `pendiente` items
- **THEN** a confirmation prompt showing the TOTAL item count and the pending count (e.g. "Se eliminarán 6 ítems de la cola, incluidos 3 pendientes. ¿Continuar? (y/N)") is displayed; declining prints a yellow cancellation and exits 0 without writing, accepting removes all items and exits 0

#### Scenario: clear all without TTY requires --yes
- **WHEN** `oc queue clear --all` runs without a TTY (no `--yes`) on a queue with `pendiente` items
- **THEN** a red error suggesting `--yes` is printed and the command exits 2 without writing

#### Scenario: clear with nothing to remove exits 0
- **WHEN** `oc queue clear --errors` runs on a queue with no `error` items
- **THEN** a yellow message is printed, the file is unchanged, and the command exits 0

#### Scenario: remove and clear reject a malformed queue file
- **WHEN** `oc queue remove 1` or `oc queue clear --processed` reads a line that does not match the canonical grammar
- **THEN** a red error identifying the malformed line is printed and the command exits 2

### Requirement: the CLI MUST expose a scan command
`oc scan <path>` MUST analyze a single `.md` file or a directory for
`[[...]]` and `$...$` markers and MUST print a Rich table with the counters
`Enlaces`, `Únicas`, `Ya curadas`, `Ya en cola` and `Nuevas`. `scan` MUST
NOT read `config.yaml` and MUST NOT call an LLM. `--tipo` MUST default to
`autor` and MUST be validated against the queue types before any file is
read. By default `scan` MUST be a dry-run that writes nothing: when new
entities exist it MUST list them and print a yellow
`Para aplicar: oc scan <path> --apply` hint and exit 1; with nothing new it
MUST print a yellow `Aviso: sin cambios` and exit 0. With `--apply` each
new entity MUST be appended as a `pendiente` item through `añadir_item`,
preserving `_meta/queue.md` byte for byte, and the command MUST print a
green count of appended items. An uninitialized project, a missing path, a
path that is not a `.md` file, an invalid `--tipo` or a malformed queue
file MUST exit 2 with a red `Error: ...`. Unreadable files MUST be skipped
with a yellow warning without aborting the batch.

#### Scenario: dry-run reports counters and writes nothing
- **WHEN** `oc scan notas/` finds three new entities and no profile or queue match
- **THEN** the table shows `Enlaces 3`, `Únicas 3`, `Ya curadas 0`, `Ya en cola 0`, `Nuevas 3`, the file `_meta/queue.md` is untouched, the yellow `Para aplicar: oc scan notas/ --apply` hint is printed and the exit code is 1

#### Scenario: apply appends only the missing entities
- **WHEN** `oc scan notas/ --apply` runs where one entity has a profile and another is already queued as `pendiente`
- **THEN** only the remaining entity is appended as `- [ ] [autor] ...`, a green count is printed and the exit code is 0

#### Scenario: a second scan is idempotent
- **WHEN** `oc scan . --apply` is run twice over the same notes
- **THEN** the first run appends the entities and the second reports `Nuevas 0` with a yellow `Aviso: sin cambios` and exit 0, without duplicating lines

#### Scenario: scan works without config.yaml
- **WHEN** `config.yaml` does not exist and `oc scan notas/ --apply` runs
- **THEN** the command completes normally without mentioning configuration

#### Scenario: an invalid type exits 2 before scanning
- **WHEN** the user runs `oc scan notas/ --tipo foo`
- **THEN** a red error listing `autor`, `obra` and `concepto` is printed and the exit code is 2, with no file read

#### Scenario: an uninitialized project exits 2
- **WHEN** `_meta/` is missing and the user runs `oc scan .`
- **THEN** a red error suggesting `oc init` is printed and the exit code is 2

#### Scenario: unreadable files do not abort the batch
- **WHEN** one file in the directory cannot be read while others can
- **THEN** a yellow warning names the file, the remaining files are still scanned, and the batch finishes with exit code 1

#### Scenario: no links exits zero with a yellow message
- **WHEN** the scanned files contain no valid markers
- **THEN** the table shows zero counters, a yellow `No se detectaron enlaces` is printed and the exit code is 0

