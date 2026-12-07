## ADDED Requirements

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
shows `Total: N` plus three tables headed `Por directorio` (keys `00_inbox`
and `10_docs`), `Por estado` and `Por tipo`; `Autores` shows the top 5 groups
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
