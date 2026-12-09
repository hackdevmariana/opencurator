## ADDED Requirements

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

## MODIFIED Requirements

### Requirement: the CLI MUST expose a stats command
`oc stats` MUST take no arguments, MUST NOT call any LLM and MUST NOT read
`config.yaml`: it MUST delegate every computation to
`core.query.estadisticas(Path.cwd())` and only render the returned
`Estadisticas`. The output MUST be Rich panels titled `Documentos`, `Autores`,
`Conceptos y tags` and `Glosario y perfiles`, with small tables: `Documentos`
shows `Total: N`, the lines `Notas totales: M` (the `notas_totales` value) and
`Relaciones totales: R` (the `relaciones_totales` value), and the tables
`Por directorio` (keys `00_inbox` and `10_docs`), `Por estado` and `Por tipo`;
when the project holds at least one relation, `Documentos` MUST additionally
show a table headed `Por tipo de relación` with one row per type and its count,
ordered count descending then type ascending, and it MUST be omitted when there
are no relations; `Autores` shows the top 5 groups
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
