## ADDED Requirements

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

## MODIFIED Requirements

### Requirement: the CLI MUST expose a stats command
`oc stats` MUST take no arguments, MUST NOT call any LLM and MUST NOT read
`config.yaml`: it MUST delegate every computation to
`core.query.estadisticas(Path.cwd())` and only render the returned
`Estadisticas`. The output MUST be Rich panels titled `Documentos`, `Autores`,
`Conceptos y tags` and `Glosario y perfiles`, with small tables: `Documentos`
shows `Total: N`, the line `Notas totales: M` (the `notas_totales` value) and
three tables headed `Por directorio` (keys `00_inbox` and `10_docs`), `Por
estado` and `Por tipo`; `Autores` shows the top 5 groups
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
