## ADDED Requirements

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

## MODIFIED Requirements

### Requirement: the CLI MUST expose a stats command
`oc stats` MUST take no arguments, MUST NOT call any LLM and MUST NOT read
`config.yaml`: it MUST delegate every computation to
`core.query.estadisticas(Path.cwd())` and only render the returned
`Estadisticas`. The output MUST be Rich panels titled `Documentos`, `Autores`,
`Conceptos y tags` and `Glosario y perfiles`, with small tables: `Documentos`
shows `Total: N`, the lines `Notas totales: M` (the `notas_totales` value),
`Relaciones totales: R` (the `relaciones_totales` value) and
`Criterios: N` (the `criterios_totales` value, ALWAYS shown), and the tables
`Por directorio` (keys `00_inbox` and `10_docs`), `Por estado` and `Por tipo`;
when the project holds at least one relation, `Documentos` MUST additionally
show a table headed `Por tipo de relación` with one row per type and its count,
ordered count descending then type ascending, and it MUST be omitted when there
are no relations; when the project holds at least one criterion, `Documentos`
MUST additionally show a table headed `Por nivel de criterio` with one row per
level and its count, ordered by level ascending, and it MUST be omitted when
there are none; `Autores` shows the top 5 groups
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
