## ADDED Requirements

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
