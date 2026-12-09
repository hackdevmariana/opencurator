# core-export Specification

## Purpose
TBD - created by archiving change 2026-12-09-add-export-obsidian. Update Purpose after archive.
## Requirements
### Requirement: core MUST provide pure functions for the Obsidian export
The `core.export.obsidian` module MUST expose two pure functions (no
Rich/Typer dependency): `renderizar_documento_obsidian(meta:
DocumentoMetadata, cuerpo: str, titulos_destino: dict[str, str]) -> str` and
`exportar_obsidian(base: Path, salida: Path, clean: bool = False) ->
tuple[int, int]`.

`renderizar_documento_obsidian` MUST return the complete Markdown of the
exported document: the frontmatter re-rendered exactly as
`DocumentoMetadata.to_frontmatter()` renders it (same field set, same YAML
options) with an `aliases: [<titulo>]` entry inserted immediately after
`titulo`, then a blank line, then `cuerpo` unchanged, byte for byte. The
function MUST NOT perform any I/O. When `meta.relaciones` is non-empty it MUST
append, separated from the body by one blank line, the section `## Relaciones`
followed by one line per relation in stored order rendered as
`- [[<destino>|<titulo destino>]] — <tipo>`, plus ` — <nota>` when the relation
has a non-empty `nota`; the title MUST come from `titulos_destino` and, when
the destination is absent from that map (a broken relation), the line MUST be
`- [[<destino>]] — <tipo>` with no alias. When there are no relations the
section MUST NOT be added.

`exportar_obsidian` MUST raise `FileNotFoundError` (the `oc init` message) when
neither `00_inbox/` nor `10_docs/` exists. It MUST load the valid documents
with `listar_documentos` (files with invalid frontmatter are skipped) and
compute `omitidos` as the number of Markdown files under those two directories
minus the number of valid documents. With zero valid documents it MUST return
`(0, omitidos)` WITHOUT creating `salida`. Otherwise it MUST create `salida`
with `mkdir(parents=True, exist_ok=True)` and, when `clean` is true, MUST
delete every `*.md` directly inside `salida` before writing. It MUST then
resolve every distinct relation destination across the valid documents with
`leer_metadatos` (destinations that do not resolve are skipped), call
`renderizar_documento_obsidian` with each document's metadata, the body
returned by `leer_documento` and that title map, and write the result to
`<salida>/<id>.md` (UTF-8), returning `(exportados, omitidos)`. It MUST NOT
read `config.yaml`, MUST NOT call any LLM, and MUST NOT modify any file under
`00_inbox/` or `10_docs/`.

#### Scenario: the frontmatter gains aliases and keeps every field
- **WHEN** a document with tags, resumen and relations is rendered
- **THEN** the output frontmatter contains `aliases: [<titulo>]` right after `titulo` and every original field is present with the same YAML rendering as `to_frontmatter()`

#### Scenario: relations render as wiki links with tipo and nota
- **WHEN** the document has a relation with destino `beta`, tipo `apoya` and a nota
- **THEN** the section `## Relaciones` contains `- [[beta|Beta título]] — apoya — <nota>`

#### Scenario: a relation without nota ends at the tipo
- **WHEN** the relation has no `nota`
- **THEN** the line ends after the tipo

#### Scenario: a broken relation keeps the id without alias
- **WHEN** the relation's destino does not resolve to any document
- **THEN** the line is `- [[gamma]] — <tipo>` (no `|alias`)

#### Scenario: a document without relations keeps its body byte for byte
- **WHEN** `meta.relaciones` is empty
- **THEN** the output has no `## Relaciones` section and the body after the blank line is byte-identical to the input `cuerpo`

#### Scenario: exportar writes one file per document and returns counters
- **WHEN** the project has two valid documents and one invalid file
- **THEN** `<salida>/<id>.md` exists for both valid documents, the function returns `(2, 1)` and no file under `00_inbox/` or `10_docs/` changes

#### Scenario: clean removes orphan files before writing
- **WHEN** `salida` holds a stale `borrado.md` and `clean=True`
- **THEN** the orphan is gone after the export while fresh documents are written

#### Scenario: zero valid documents skip the output folder
- **WHEN** every file has invalid frontmatter (or the directories are empty)
- **THEN** the function returns `(0, n)` and `salida` does not exist afterwards

#### Scenario: a missing project fails with oc init
- **WHEN** neither `00_inbox/` nor `10_docs/` exists
- **THEN** `FileNotFoundError` mentioning `oc init` is raised

#### Scenario: the render function is pure
- **WHEN** `renderizar_documento_obsidian` is called
- **THEN** no file is read or written (only the given values are used)

