# Spec delta: cli-layer

## ADDED Requirements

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
