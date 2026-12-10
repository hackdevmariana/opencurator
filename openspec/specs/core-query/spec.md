# core-query Specification

## Purpose
TBD - created by archiving change add-mcp-server. Update Purpose after archive.
## Requirements
### Requirement: core MUST provide pure query functions over a project base
The `core.query` module MUST expose pure functions (no Rich/Typer dependency)
that read an OpenCurator project rooted at `base: Path`. `rutas_documentos`
MUST return the sorted `.md` files under `00_inbox/` and `10_docs/` and MUST
raise `FileNotFoundError` with a message that tells the user to run `oc init`
when neither directory exists. `listar_documentos(base, tipo=None)` MUST
return `ResumenDocumento` records (id, titulo, tipo, estado_revision,
ruta_relativa) ordered by id, MUST omit files with invalid frontmatter and
MUST filter by `tipo` when given. `leer_documento(base, id_o_nombre)` MUST
resolve a document by exact id or by file stem, MUST return
`(DocumentoMetadata, cuerpo)` and MUST raise `FileNotFoundError` when no
document matches. `leer_metadatos` MUST resolve the same way and return only
the validated metadata. `leer_notas(base, id_o_nombre)` MUST resolve like
`leer_metadatos`, MUST return the document's `Nota` records in stored order
and MUST return an empty list when the document has no notes.
`añadir_nota(base, id_o_nombre, contenido)` MUST resolve the document, append
a `Nota` whose `fecha` is the current UTC time in ISO-8601 form, rewrite only
that file with the Markdown body preserved unchanged, MUST raise
`FileNotFoundError` when no document matches and MUST raise `ValueError` when
`contenido` is empty or whitespace-only (without modifying the file).
`añadir_relacion(base, origen, destino, tipo, nota=None,
origen_relacion="manual", estado_relacion="verificado")` MUST resolve BOTH
documents by exact id or file stem and MUST return `bool`: `True` when the link
was created, `False` when an identical relation (same resolved `destino` id and
same `tipo`) already exists on `origen`, in which case the file MUST NOT be
modified. It MUST validate in this order, before any write: `origen_relacion`
outside `("manual", "ia", "importado")` or `estado_relacion` outside
`("propuesto", "verificado", "descartado")` → `ValueError` listing the allowed
values; `tipo` outside `TIPOS_RELACION` → `ValueError` listing the canonical
types; unknown `destino` → `FileNotFoundError`; unknown `origen` →
`FileNotFoundError`; both resolving to the same document → `ValueError`;
duplicate → return `False` — the relative order of those pre-existing checks
MUST NOT change. On success it MUST append a `Relacion` with the resolved
destination id, the given `tipo`, `nota`, `origen=origen_relacion` and
`estado=estado_relacion`, and MUST rewrite only that file's frontmatter with
`to_frontmatter()` and the Markdown body preserved unchanged (the same
round-trip as `añadir_nota`). `leer_relaciones(base,
id_o_nombre)` MUST resolve like `leer_metadatos`, MUST return the document's
`Relacion` records in stored order and MUST return an empty list when the
document has no `relaciones` field.
`ObraResumen` MUST be a frozen dataclass with fields `id`, `titulo`,
`autor_original: str | None` (None when the document has no `autor`) and
`ruta: Path`. `listar_obras_por_autor(base)` MUST return a mapping from
normalized author name to the list of the author's `ObraResumen` records: it
MUST walk the documents of `rutas_documentos`, MUST skip files with invalid
frontmatter as `listar_documentos` does, MUST emit one entry per normalized
author of each document (so a multi-author document appears under every
author), MUST normalize author names with `normalizar_autor` from `core.names`,
MUST ignore author strings that normalize to an empty string, MUST group
documents without `autor` (absent or empty) under the key `desconocido` with
`autor_original=None`, MUST order the keys by author name and each list by
`titulo` case-insensitively, and MUST raise `FileNotFoundError` mentioning
`oc init` when neither `00_inbox/` nor `10_docs/` exists.
`buscar_documentos(base, consulta, campo="texto")`
MUST accept `campo` in `{texto, tags, conceptos, autor}` (otherwise
`ValueError`), MUST search case- and accent-insensitively (`texto` searches
title, body and the contents of every note), and MUST return
`ResultadoBusqueda` records with a ~200
character snippet around the first match. `leer_glosario(base)` MUST return
`EntradaGlosario` records with the original section title and the definition
parsed by `parsear_glosario` and MUST raise `FileNotFoundError` when
`_meta/glosario.md` is missing. `leer_perfil(base, entidad_o_slug)` MUST
resolve by exact slug first and, when absent, MUST fall back to matching the
normalized `entidad` field in the frontmatter of profiles under
`_meta/perfiles/` (using the same author-name normalization as profile
generation); it MUST return the profile Markdown content or `None` only when
neither matches.

`estadisticas(base)` MUST return a frozen `Estadisticas` dataclass computed
from `listar_documentos`, `leer_metadatos` and `leer_glosario` containing: the
total number of valid documents with breakdowns by directory (`por_directorio`
with the keys `00_inbox` and `10_docs` always present, 0 when empty), by
`estado_revision` and by `tipo` (observed values only); the total number of
notes across all valid documents (`notas_totales`); the total number of
relations across all valid documents (`relaciones_totales`) and the number of
relations per type (`relaciones_por_tipo`, a dict built count descending then
type ascending); the top 5 authors by
number of documents in which they appear; the top 10 concepts with the number
of documents that contain them; the top 10 tags with the number of documents
that contain them; a `GlosarioEstadisticas` with the total number of terms and
the number of definitions equal to the `_(definición no disponible)_`
placeholder (field `None` when `_meta/glosario.md` does not exist, instead of
raising); and the number of `*.md` files under `_meta/perfiles/` (0 when the
directory does not exist); and `vencidos`, equal to the number of documents
returned by `documentos_vencidos(base)` (the default 180-day threshold); and
`vencidos_por_confianza: dict[str, int]`, counting the expired documents by
their `nivel_confianza` (documents without one counted as `sin_verificar`),
ordered by level ascending.
Authors MUST be grouped with `normalizar_autor`
from `core.names` so that name variants share one entry: each group counts
each document at most once, its label is the most frequent original form
across the documents, and ties on that frequency are broken by the first
appearance in route order (`00_inbox/` first, then `10_docs/`, alphabetical
within each directory). Concepts and tags MUST be counted exactly as they
appear in the frontmatter (already slugs), each value counting at most once
per document. Every ranking MUST be deterministic: count descending, then
value ascending (the label for authors, the value itself for concepts and
tags). Documents with invalid frontmatter MUST be skipped as
`listar_documentos` does, and a missing project MUST still raise
`FileNotFoundError`.

`referencias_entrantes(base, id_o_nombre)` MUST resolve the document by exact
id or file stem and MUST return `list[ReferenciaEntrante]`, where
`ReferenciaEntrante` is a frozen dataclass with fields `documento_origen:
str`, `tipo_referencia: Literal["relacion", "basado_en"]` and `indice: int`
(the position inside the origin's `relaciones` or `basado_en` list). It MUST
walk the valid documents (skipping files with invalid frontmatter as
`listar_documentos` does) and MUST collect (a) every `relacion` whose
`destino` equals the resolved id and (b) every `basado_en` whose
`documento_id` equals the resolved id, ordered deterministically by
`(documento_origen, tipo_referencia, indice)`; an unknown document MUST
raise `FileNotFoundError` and a missing project MUST raise
`FileNotFoundError` mentioning `oc init`. `eliminar_documento(base,
id_o_nombre, cascade=False)` MUST resolve the document with the same errors
and MUST return the frozen dataclass `ResumenBorrado` with fields
`id_borrado: str`, `referencias_purgadas: int` and `documentos_afectados:
int`. When `cascade` is `False` and `referencias_entrantes` is non-empty it
MUST delete nothing and MUST raise a `ValueError` whose message states the
number of references, the number of documents holding them and the
`--cascade` hint. When it proceeds it MUST delete the document's file and,
only when `cascade` is `True`, MUST purge the incoming references by
rewriting the frontmatter of each affected document with the same
`to_frontmatter()` round-trip as `añadir_nota` (the Markdown body preserved
unchanged), deleting relation and dependency entries by descending index;
documents whose `libro_original` equals the resolved id MUST NOT be
rewritten — chapters stay intact and their `libro_original` is never
scrubbed. The purge MUST complete before the file is unlinked so a failed
write leaves the target document in place, and no other file under
`00_inbox/` or `10_docs/` (nor any `_meta/` file) MUST be modified.

`listar_criterios(base, nivel=None)` MUST return a list of frozen
`ResumenCriterio` records with fields `id`, `titulo`, `nivel`, `ambito` and
`ruta_relativa`, computed from `listar_documentos(base, tipo="criterio")` plus
each criterion's metadata (the schema guarantees every criterion declares a
`nivel`), filtered by exact `nivel` when it is given and kept in document order;
it MUST return `[]` when there are no criteria. The `Estadisticas` dataclass MUST
additionally expose `criterios_totales: int` and `criterios_por_nivel:
dict[str, int]`: `estadisticas` MUST count every valid `criterio` document
exactly once and MUST order `criterios_por_nivel` by count descending then level
ascending so repeated runs return the same sequence.

#### Scenario: listar_documentos returns summaries and skips invalid files
- **WHEN** the project has two valid documents and one file with invalid frontmatter
- **THEN** `listar_documentos` returns two summaries ordered by id and does not raise

#### Scenario: listar_documentos filters by tipo
- **WHEN** `listar_documentos(base, tipo="fuente")` is called
- **THEN** only documents whose `tipo` is `fuente` are returned

#### Scenario: rutas_documentos fails without project directories
- **WHEN** neither `00_inbox/` nor `10_docs/` exists under `base`
- **THEN** a `FileNotFoundError` mentioning `oc init` is raised

#### Scenario: leer_documento resolves by id and by stem
- **WHEN** a document file `otro-nombre.md` has frontmatter id `mi-doc`
- **THEN** `leer_documento(base, "mi-doc")` resolves by id and `leer_documento(base, "otro-nombre")` resolves by file stem, and both return the same metadata and body

#### Scenario: leer_documento raises for an unknown document
- **WHEN** no document matches the given id or name
- **THEN** `leer_documento` raises `FileNotFoundError`

#### Scenario: añadir_nota appends a note and preserves the body
- **WHEN** `añadir_nota(base, "mi-doc", "revisar página 12")` runs on a document with a Markdown body
- **THEN** the frontmatter gains exactly one note whose `fecha` is an ISO-8601 UTC timestamp and whose `contenido` is `revisar página 12`, and the body text is unchanged

#### Scenario: añadir_nota fails clearly without writing
- **WHEN** `añadir_nota` is called with an unknown document id, or with blank content on an existing document
- **THEN** it raises `FileNotFoundError` or `ValueError` respectively and no file is modified

#### Scenario: leer_notas returns stored notes in order
- **WHEN** a document's frontmatter holds two notes
- **THEN** `leer_notas` returns both `Nota` records in stored order

#### Scenario: leer_notas returns an empty list without notes
- **WHEN** a document has no `notas` field
- **THEN** `leer_notas(base, id)` returns `[]`

#### Scenario: listar_obras_por_autor groups works by normalized author
- **WHEN** the fixture holds two documents authored by Mises, one by Hoppe and one without `autor`
- **THEN** the mapping has one key per normalized author plus `desconocido`, both Mises documents appear under the Mises key with their `autor_original`, the Hoppe document appears under the Hoppe key and the document without `autor` appears under `desconocido` with `autor_original=None`

#### Scenario: listar_obras_por_autor orders authors and titles deterministically
- **WHEN** `listar_obras_por_autor(base)` is called twice on the same project
- **THEN** the keys are in ascending author order and each author's works are in ascending case-insensitive title order both times

#### Scenario: multi-author documents appear under every author
- **WHEN** a document lists `autor: ["Ludwig von Mises", "Friedrich A. Hayek"]`
- **THEN** its `ObraResumen` appears under both normalized author keys

#### Scenario: listar_obras_por_autor skips invalid files and fails without a project
- **WHEN** the project has one invalid file, or neither `00_inbox/` nor `10_docs/` exists
- **THEN** the invalid file is skipped, and a missing project raises `FileNotFoundError` mentioning `oc init`

#### Scenario: buscar_documentos finds accent-insensitive text with a snippet
- **WHEN** the body contains `acción humana` and the query is `accion`
- **THEN** the result includes the document with a snippet containing the match

#### Scenario: buscar_documentos matches note content
- **WHEN** only a note contains `obiter dictum` and the query is `obiter dictum`
- **THEN** the document is returned with a snippet around the note text

#### Scenario: buscar_documentos rejects an unknown campo
- **WHEN** `buscar_documentos` is called with `campo="titulo"`
- **THEN** a `ValueError` is raised

#### Scenario: leer_glosario returns original terms
- **WHEN** `_meta/glosario.md` contains a section `### Acción humana`
- **THEN** `leer_glosario` returns an entry whose `termino` is `Acción humana` and whose definition comes from the glossary

#### Scenario: leer_perfil returns content or None
- **WHEN** a profile exists for `Ludwig von Mises` but not for `Otra`
- **THEN** `leer_perfil(base, "Ludwig von Mises")` returns the Markdown and `leer_perfil(base, "Otra")` returns `None`

#### Scenario: leer_perfil resolves a name variant
- **WHEN** only `murray-n-rothbard.md` exists with frontmatter entity `Murray N. Rothbard` and the query is `Murray Rothbard`
- **THEN** `leer_perfil(base, "Murray Rothbard")` returns that profile's Markdown

#### Scenario: estadisticas aggregates a document fixture
- **WHEN** a fixture has three valid documents across `00_inbox/` and
  `10_docs/` with repeated authors plus shared concepts and tags
- **THEN** `total`, `por_directorio`, `por_estado` and `por_tipo` match the
  fixture, `autores` starts with the most frequent author group (top 5) and
  `conceptos`/`tags` are the top 10 with their document counts

#### Scenario: estadisticas counts notes
- **WHEN** two valid documents hold one and two notes respectively
- **THEN** `estadisticas(base).notas_totales` is 3

#### Scenario: añadir_relacion appends a typed link and preserves the body
- **WHEN** `añadir_relacion(base, "mi-doc", "otro-doc", "apoya", "coincide en el cap. 3")` runs on a document with a Markdown body
- **THEN** the origin frontmatter gains exactly one relation with destino `otro-doc`, tipo `apoya`, nota `coincide en el cap. 3`, origen `manual` and estado `verificado`, and the body text is unchanged

#### Scenario: añadir_relacion fails clearly without writing
- **WHEN** it is called with an unknown destination, with the same document as both ends, or with a `tipo` outside the canonical set
- **THEN** it raises `FileNotFoundError`, `ValueError` (self-link) or `ValueError` listing the canonical types respectively, and no file is modified

#### Scenario: añadir_relacion does not duplicate an identical link
- **WHEN** the origin already holds a relation with the same destino id and tipo
- **THEN** it returns `False`, no second entry is appended and the file is unchanged

#### Scenario: leer_relaciones returns stored relations in order
- **WHEN** a document's frontmatter holds two relations
- **THEN** `leer_relaciones` returns both `Relacion` records in stored order

#### Scenario: leer_relaciones returns an empty list without relations
- **WHEN** a document has no `relaciones` field
- **THEN** `leer_relaciones(base, id)` returns `[]`

#### Scenario: estadisticas counts relations by type
- **WHEN** two documents hold one `apoya` and two `refuta` relations in total
- **THEN** `estadisticas(base).relaciones_totales` is 3 and `relaciones_por_tipo` is `{"refuta": 2, "apoya": 1}` (count descending, type ascending)

#### Scenario: estadisticas groups author name variants
- **WHEN** two documents list the author `Murray N. Rothbard` and one lists
  `Murray Rothbard`
- **THEN** `autores` contains a single entry labelled `Murray N. Rothbard`
  with a count of 3 documents

#### Scenario: author label ties follow route order
- **WHEN** two original forms of the same normalized author appear in the
  same number of documents
- **THEN** the label is the form whose first document comes first in route
  order (`00_inbox/` before `10_docs/`, alphabetical within each)

#### Scenario: estadisticas reports glossary placeholders
- **WHEN** `_meta/glosario.md` has four terms of which one definition is
  `_(definición no disponible)_`
- **THEN** `glosario.total_terminos` is 4 and
  `glosario.definiciones_placeholder` is 1

#### Scenario: estadisticas tolerates a missing glossary
- **WHEN** `_meta/glosario.md` does not exist
- **THEN** `estadisticas(base).glosario` is `None` and no exception is raised

#### Scenario: estadisticas counts profiles and tolerates a missing directory
- **WHEN** `_meta/perfiles/` contains one Markdown file, or does not exist
- **THEN** `perfiles` is 1 in the first case and 0 in the second

#### Scenario: estadisticas fails without a project
- **WHEN** neither `00_inbox/` nor `10_docs/` exists under `base`
- **THEN** `estadisticas(base)` raises `FileNotFoundError` mentioning
  `oc init`

#### Scenario: rankings are deterministic
- **WHEN** two entries share the same count
- **THEN** they are ordered by value ascending, so repeated runs return the
  same sequence

#### Scenario: añadir_relacion persists configurable traceability
- **WHEN** `añadir_relacion(base, "origen", "destino", "apoya", "del LLM", origen_relacion="ia", estado_relacion="propuesto")` runs on a valid project
- **THEN** the stored relation carries origen `ia`, estado `propuesto` and nota `del LLM`, and the Markdown body is unchanged

#### Scenario: añadir_relacion rejects invalid traceability without writing
- **WHEN** it is called with `origen_relacion="bot"` or with `estado_relacion="pendiente"`
- **THEN** a `ValueError` listing the allowed values for that field is raised and no file is modified

#### Scenario: incoming references are detected from relations and dependencies
- **WHEN** `beta` stores `relaciones[1].destino == "alfa"` and `gamma` stores `basado_en[0].documento_id == "alfa"`
- **THEN** `referencias_entrantes(base, "alfa")` returns `ReferenciaEntrante("beta", "relacion", 1)` and `ReferenciaEntrante("gamma", "basado_en", 0)` ordered by `(documento_origen, tipo_referencia, indice)`

#### Scenario: removing an unreferenced document deletes only its file
- **WHEN** `eliminar_documento(base, "alfa")` runs on a document nothing points to
- **THEN** `alfa.md` is deleted, every other file is byte-identical and it returns `ResumenBorrado("alfa", 0, 0)`

#### Scenario: cascade purges references and preserves the affected bodies
- **WHEN** `eliminar_documento(base, "alfa", cascade=True)` runs while `beta` holds a relation and `gamma` a `basado_en` pointing to `alfa`
- **THEN** `alfa.md` is deleted, both entries are gone from `beta` and `gamma`, their Markdown bodies are unchanged and it returns `ResumenBorrado("alfa", 2, 2)`

#### Scenario: without cascade and with references nothing is written
- **WHEN** `eliminar_documento(base, "alfa")` runs while another document points to `alfa`
- **THEN** a `ValueError` states the number of references and the number of documents holding them plus the `--cascade` hint, and no file is deleted or modified

#### Scenario: chapters of the deleted document stay intact
- **WHEN** a document with `libro_original == "alfa"` also holds a relation to `alfa` and `eliminar_documento(base, "alfa", cascade=True)` runs
- **THEN** `alfa.md` is deleted while the chapter file is still present and byte-identical (its relation and `libro_original` unchanged) and it returns `ResumenBorrado("alfa", 0, 0)`

#### Scenario: an unknown document or a missing project fails
- **WHEN** either function runs for an unknown id, or in a directory without `00_inbox/` and `10_docs/`
- **THEN** each raises `FileNotFoundError` (the second mentioning `oc init`) and no file is modified

#### Scenario: listar_criterios filters by level
- **WHEN** the project holds one `preferencia` and two `obligacion` criteria and `listar_criterios(base, nivel="obligacion")` runs
- **THEN** it returns the two `obligacion` `ResumenCriterio` records with their id, titulo, nivel, ambito and ruta_relativa, in document order

#### Scenario: listar_criterios returns every criterion without a filter
- **WHEN** `listar_criterios(base)` runs over a project with criteria
- **THEN** all of them are returned in document order, and `[]` when there are none

#### Scenario: statistics count criteria by level deterministically
- **WHEN** the project holds two `obligacion` and one `preferencia` criterion
- **THEN** `estadisticas(base)` reports `criterios_totales == 3` and `criterios_por_nivel` ordered `obligacion` (2) before `preferencia` (1)

#### Scenario: estadisticas counts expired documents
- **WHEN** the project holds one document verified 200 days ago and one verified today
- **THEN** `estadisticas(base).vencidos` is 1

#### Scenario: estadisticas counts expired documents by confidence
- **WHEN** the project holds expired documents with `nivel_confianza` `alto` and `medio` and one expired without `nivel_confianza`
- **THEN** `estadisticas(base).vencidos` is 3 and `vencidos_por_confianza` is `{"alto": 1, "medio": 1, "sin_verificar": 1}`

### Requirement: candidate detection MUST find document pairs with metadata signals
`core.query` MUST expose the frozen dataclass `ParCandidato` with fields
`origen: str`, `destino: str` and `señales: dict[str, Any]`, and the pure
function `detectar_candidatos(base: Path) -> list[ParCandidato]` with no
Rich/Typer dependency. It MUST raise `FileNotFoundError` (the `oc init`
message) when neither `00_inbox/` nor `10_docs/` exists, MUST NOT call any LLM
and MUST NOT modify any file. It MUST walk the documents returned by
`listar_documentos` (ordered by id) and consider every unordered pair exactly
once, with `origen` being the document that comes first in that order and
`destino` the other one. For each pair it MUST compute these signals:
`autor_compartido` — the authors present in both documents after normalization
with `normalizar_autor`, listed in the origin's order and rendered with the
origin's original spelling; `conceptos_compartidos` and `tags_compartidos` —
exact-string intersections preserving the origin's order; `cita_directa` —
`"<origen> cita a <destino>"` when any `fuentes[].titulo` of the origin
slugifies (with `slugificar`) to the destination document's title slug, else
`"<destino> cita a <origen>"` when the reverse holds (the origin direction
wins when both hold), absent otherwise. Only signals with a non-empty value
MUST appear in `señales`, under the fixed key order `autor_compartido`,
`conceptos_compartidos`, `tags_compartidos`, `cita_directa`. Pairs with no
signals MUST be omitted, and the returned list MUST be ordered by (`origen`,
`destino`).

#### Scenario: a shared author is detected despite spelling variants
- **WHEN** two documents list "Ludwig von Mises" and "Ludwig Mises"
- **THEN** the pair is returned with `autor_compartido` containing the origin's
  original spelling

#### Scenario: shared concepts and tags are detected
- **WHEN** two documents share a concept or a tag string
- **THEN** the pair is returned with `conceptos_compartidos` / `tags_compartidos`
  in the origin's order

#### Scenario: a pair without signals is omitted
- **WHEN** two documents share no author, concept, tag or citation
- **THEN** the pair is not in the result

#### Scenario: only non-empty signals appear
- **WHEN** a pair is detected only by a shared author
- **THEN** `señales` contains exactly the key `autor_compartido`

#### Scenario: a direct citation is detected in either direction
- **WHEN** a `fuentes[].titulo` of one document slugifies to the other
  document's title slug
- **THEN** `cita_directa` reads "<citing> cita a <cited>"

#### Scenario: the result is deterministic and ordered
- **WHEN** the project has several candidate pairs
- **THEN** the pairs come back ordered by (origen, destino)

#### Scenario: an empty project yields no candidates
- **WHEN** the directories exist but hold no documents
- **THEN** `[]` is returned

#### Scenario: a missing project fails with oc init
- **WHEN** neither `00_inbox/` nor `10_docs/` exists
- **THEN** `FileNotFoundError` mentioning `oc init` is raised

#### Scenario: detection does not modify any file
- **WHEN** candidates are detected
- **THEN** every file under `00_inbox/` and `10_docs/` is byte-identical

### Requirement: expired documents MUST be listed deterministically
`core.query` MUST expose the frozen dataclass `DocumentoVencido` with fields
`id: str`, `titulo: str`, `fecha_verificacion: datetime`,
`dias_desde_verificacion: Optional[int]`, `nivel_confianza: Optional[str]`,
`verificado_por: Optional[str]` and `ruta_relativa: str`, and the pure
functions `documentos_vencidos(base: Path, dias_max: int = 180, ahora:
Optional[datetime] = None) -> list[DocumentoVencido]` and
`vigencia_caducada(base: Path, ahora: Optional[datetime] = None) ->
list[DocumentoVencido]`, with no Rich/Typer dependency, no LLM and no file
writes.

`documentos_vencidos` MUST walk the valid documents (skipping files with
invalid frontmatter as `listar_documentos` does), MUST consider only
documents whose `vigencia.fecha_verificacion` is present, MUST compute
`dias_desde_verificacion` as `(ahora - fecha_verificacion).days` with `ahora`
defaulting to the current UTC time (a naive `fecha_verificacion` MUST be
treated as UTC), MUST return only documents where that value is strictly
greater than `dias_max`, MUST order the result by `dias_desde_verificacion`
descending then `id` ascending, and MUST raise `FileNotFoundError` mentioning
`oc init` when neither `00_inbox/` nor `10_docs/` exists.

`vigencia_caducada` MUST return the valid documents whose
`vigencia.caduca_en` is present and `<= ahora` (same default for `ahora`),
with `dias_desde_verificacion` `None` when the document has no
`fecha_verificacion` (otherwise computed as above), ordered by
`dias_desde_verificacion` descending with `None` last then `id` ascending,
and the same `oc init` error.

#### Scenario: only documents past the threshold are returned
- **WHEN** the fixture holds one document verified today, one verified 200 days ago and one without fecha_verificacion, and `documentos_vencidos(base)` runs
- **THEN** only the 200-day document is returned with `dias_desde_verificacion` 200, its `nivel_confianza` and `ruta_relativa`

#### Scenario: a document exactly at the threshold is not returned
- **WHEN** a document was verified exactly `dias_max` days ago
- **THEN** it is not included (the comparison is strictly greater)

#### Scenario: a custom threshold changes the cut
- **WHEN** `documentos_vencidos(base, dias_max=365)` runs on the same fixture
- **THEN** `[]` is returned

#### Scenario: the order is deterministic
- **WHEN** two documents expired 250 and 200 days ago and a third ties with one of them on days
- **THEN** they come back by days descending, ties broken by `id` ascending

#### Scenario: caducados are filtered by caduca_en
- **WHEN** one document has `caduca_en` in the past, one in the future and one without it
- **THEN** only the past one is returned by `vigencia_caducada`

#### Scenario: a missing project fails with oc init
- **WHEN** neither `00_inbox/` nor `10_docs/` exists
- **THEN** `FileNotFoundError` mentioning `oc init` is raised and no file is modified

### Requirement: vigencia MUST be updatable through a pure core function
`core.query` MUST expose the pure function `actualizar_vigencia(base,
id_o_nombre, *, fuente=None, confianza="medio", caduca_en=None,
verificado_por="manual", ahora=None) -> DocumentoMetadata` with no Rich/Typer
dependency. It MUST resolve the document by exact id or file stem, raising
`FileNotFoundError` when unknown and `FileNotFoundError` mentioning
`oc init` when the project is missing; it MUST raise `ValueError` listing
`alto`, `medio` and `bajo` when `confianza` is outside that set, before any
write. It MUST set `vigencia.fecha_verificacion` to `ahora` (default current
UTC), `vigencia.estado` to `"vigente"`, `vigencia.nivel_confianza` to
`confianza` and `vigencia.verificado_por` to `verificado_por`;
`vigencia.fuente_verificacion` and `vigencia.caduca_en` MUST be set only when
the corresponding argument is given (previous values are kept otherwise). It
MUST rewrite only that file's frontmatter with the same `to_frontmatter()`
round-trip as `añadir_nota`, the Markdown body preserved byte for byte, and
MUST NOT modify any other file.

#### Scenario: verify updates the tracing fields and preserves the body
- **WHEN** `actualizar_vigencia(base, "alfa", confianza="alto", fuente="https://ejemplo.org", verificado_por="luis")` runs on a document with a Markdown body
- **THEN** the frontmatter gains the current UTC `fecha_verificacion`, `estado: vigente`, `nivel_confianza: alto`, the fuente and `verificado_por: luis`, and the body is byte-identical

#### Scenario: fields not given are kept
- **WHEN** the document already holds `caduca_en` and `fuente_verificacion` and neither argument is passed
- **THEN** both previous values survive the update

#### Scenario: an invalid confianza fails without writing
- **WHEN** `confianza="altisimo"` is passed
- **THEN** a `ValueError` lists `alto`, `medio` and `bajo` and no file is modified

#### Scenario: unknown document or missing project fails
- **WHEN** the id does not exist, or neither `00_inbox/` nor `10_docs/` exists
- **THEN** `FileNotFoundError` is raised (the second mentioning `oc init`) and no file is modified

