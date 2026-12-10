## ADDED Requirements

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

## MODIFIED Requirements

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
