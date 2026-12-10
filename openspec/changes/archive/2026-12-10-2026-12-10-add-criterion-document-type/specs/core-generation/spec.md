## ADDED Requirements

### Requirement: criterion scaffolding MUST render and persist curator criteria without an LLM
The `core.generation.criterion` module MUST expose the pure functions
`renderizar_criterio(titulo, nivel, ambito=None, descripcion=None) -> str` and
`crear_criterio(base, titulo, nivel, ambito=None, descripcion=None) -> Path`,
with no Rich/Typer dependency and no LLM or `config.yaml` access (the criterion
is authored by the human; the module only structures it).

`renderizar_criterio` MUST return the complete Markdown: a frontmatter built
through `DocumentoMetadata` with `tipo: criterio`, `id =
DocumentoMetadata.generar_id(titulo)`, the given `titulo`, `nivel`, `ambito`
(when given), `fecha_decision` set to the current UTC time,
`fecha_creacion`/`fecha_modificacion` equal to that same timestamp,
`revision.estado = borrador` and a single synthetic `FuenteItem` of `tipo:
manual`; followed by the `# <titulo>` heading and the fixed body sections: the
level section (`## Preferencia`, `## Obligación`, `## Restricción` or
`## Excepción` according to `nivel`), `## Motivación` and
`## Alternativas descartadas`. When `descripcion` is given it MUST be the first
paragraph of the level section. The function MUST NOT perform any file I/O.

`crear_criterio` MUST raise `FileNotFoundError` (the `oc init` message) when
neither `00_inbox/` nor `10_docs/` exists; MUST refuse with `ValueError` when a
document with the resulting id already exists — by file stem or by stored id —
without writing anything; MUST write the `renderizar_criterio` output to
`00_inbox/<id>.md` (UTF-8) and return that `Path`. It MUST NOT overwrite any
file and MUST NOT touch `10_docs/` or `_meta/`.

#### Scenario: the rendered criterion has a valid frontmatter
- **WHEN** `renderizar_criterio("Preferir fuentes primarias", "preferencia", ambito="personal", descripcion="Cito siempre que pueda.")` runs
- **THEN** the output parses via `DocumentoMetadata.desde_markdown` with `tipo: criterio`, `nivel: preferencia`, `ambito: personal`, a `fecha_decision` datetime and `revision.estado: borrador`

#### Scenario: each level renders its own section
- **WHEN** `renderizar_criterio` runs once per level
- **THEN** the body contains exactly the matching `## Preferencia` / `## Obligación` / `## Restricción` / `## Excepción` section followed by `## Motivación` and `## Alternativas descartadas`

#### Scenario: the description heads the level section
- **WHEN** a `descripcion` is given
- **THEN** it appears as the first paragraph right after the level heading

#### Scenario: creating writes the file under 00_inbox
- **WHEN** `crear_criterio(base, "Preferir fuentes primarias", "preferencia")` runs in an initialized project
- **THEN** `00_inbox/preferir-fuentes-primarias.md` exists and the returned path is that file

#### Scenario: an existing id is refused without writing
- **WHEN** the same title is created twice (or a document already holds the id)
- **THEN** `ValueError` is raised, the existing file stays byte-identical and no file is created

#### Scenario: a missing project fails with oc init
- **WHEN** neither `00_inbox/` nor `10_docs/` exists
- **THEN** `FileNotFoundError` mentioning `oc init` is raised
