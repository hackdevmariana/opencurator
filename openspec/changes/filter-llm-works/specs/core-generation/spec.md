## MODIFIED Requirements

### Requirement: the profile MUST be rendered from LLM sections and references
The profile MUST contain a Resumen of 4-5 sentences, an `Ideas clave /
Contribuciones` bullet list of 5-7 specific items and an `Obras mencionadas`
list, plus a `Referencias` section linking every source document relatively
from `_meta/perfiles/` ordered by mention count descending and then by title.
The Resumen prompt MUST demand biographical/intellectual information whenever
available (life years, nationality, school of thought, main role and main
works); the ideas prompt MUST demand all key ideas, theories, concepts or
contributions with specific bullets rather than generic ones; the works prompt
MUST demand every work with its full title, each work listed only once and the
note `(¿autoría incierta?)` when authorship is doubtful. The context MUST be
truncated to at most 3000 characters, ending with `... [contexto truncado]` when
truncation happens, and the truncated context MUST be reused for the call or
calls of the invocation. By default the three sections MUST be generated in
three independent calls; in quick mode a single call MUST produce all three
sections with the same exhaustiveness instructions. `extraer_obras_de_metadatos`
MUST collect deterministic works from the metadata: the `titulo` of every
document where the entity appears in `autor` and the `titulo` of every `fuente`
whose `autor` includes the entity, ignoring null titles. Author matching MUST
normalize both sides by lowercasing, stripping diacritics, dropping middle
initials and common particles, and MUST accept an author when the entity's
normalized name tokens are a subset of the author's tokens, so "Murray N.
Rothbard" matches "Murray Rothbard" and "Ludwig von Mises" matches "Ludwig
Mises" and "Mises". It MUST ALSO discard generic
container titles: a title that is null, shorter than 5 characters, or whose
trimmed lowercase form belongs to a blacklist of generic titles (such as
`Título del documento`, `Introducción`, `Prefacio`, `Prólogo`, `Sin título`,
`Untitled`, `Documento` or `Archivo`) MUST NOT become a work. The same title
validation MUST apply to every LLM work: a title that is null, shorter than 5
characters or in the generic blacklist MUST be discarded silently before the
merge, so LLM works MUST NOT introduce generic container titles that the
metadata path would reject.

Every LLM work MUST ALSO pass an authorship cross-check against the
knowledge-base documents. `_verificar_autoria(entidad, titulo, documentos)`
MUST compare `slugificar(titulo)` with the slug of each document `titulo`; when
a document matches and its `autor` includes the entity (normalized with
`normalizar_autor`, using the same token-subset matching described above), the
work MUST be kept; when a document matches and its `autor` does not include the
entity, the work MUST be discarded; when a matching document has no `autor`
(absent or empty), the work MUST be kept because authorship cannot be verified;
when no document matches, the work MUST be kept because the work may be real.
Discards MUST be silent: no warning, no section failure and no change to the
exit code. When the documents are not provided, the authorship check MUST be
skipped and the LLM works MUST only go through the title validation.

The works section
MUST combine the
metadata works (base, `origen: metadatos`) with the LLM works (`origen: ia`)
without duplicating any work, comparing by slug key and keeping the metadata
entry on collision. When the LLM works are all discarded and the metadata
works are empty, the section MUST show the `SIN_OBRAS` placeholder instead of
the unfiltered LLM list.
After that merge, when the works list has at least 5
entries, a single LLM call MUST detect titles that are translations of the same
book and MUST keep one entry per group, preferring the entry with
`origen: metadatos` and otherwise the first entry in the original order while
preserving that order. The deduplication prompt MUST list every work numbered,
MUST request `{"duplicados": [["título1", "título2"], ...]}` (or
`{"duplicados": []}` when there are none) and MUST respond only in Spanish.
Duplicate pairs MUST be compared by slug (case- and accent-insensitive), MUST
be treated transitively, and pairs whose titles are absent from the list MUST
be ignored. With fewer than 5 works no deduplication call MUST be made. A
deduplication failure (LLM error or invalid JSON) MUST keep the works unchanged,
MUST surface a non-fatal warning to the user, and MUST NOT change the exit code.
Any final section content containing CJK characters MUST be
rejected as a section failure, except for metadata works. An LLM failure for one
section MUST NOT abort the profile: that section MUST be rendered with the
placeholder `_(no disponible)_` and the failure reported; if the works call
fails, the metadata works MUST still be rendered.

#### Scenario: all four sections are present
- **WHEN** the LLM succeeds for every section
- **THEN** the artifact contains `Resumen`, `Ideas clave`, `Obras mencionadas`
  and `Referencias`

#### Scenario: a section failure does not abort the profile
- **WHEN** the LLM fails for one section but succeeds for the others
- **THEN** the profile is still written, the failed section carries the
  placeholder `_(no disponible)_` and the failure is reported

#### Scenario: long context is truncated with the marker
- **WHEN** the mention context exceeds 3000 characters
- **THEN** every profile prompt receives at most 3000 characters and ends with
  `... [contexto truncado]`

#### Scenario: a CJK section is rejected
- **WHEN** the LLM returns a section containing Chinese characters
- **THEN** that section uses the placeholder and counts as a failure while the
  remaining sections are kept

#### Scenario: quick mode uses a single call
- **WHEN** the profile is generated in quick mode
- **THEN** exactly one LLM call produces the Resumen, Ideas clave and Obras
  mencionadas sections with the exhaustive instructions

#### Scenario: the summary prompt demands exhaustiveness
- **WHEN** a Resumen prompt is built
- **THEN** it requires biographical/intellectual data and a minimum of 4-5
  sentences in Spanish

#### Scenario: works are extracted from metadata
- **WHEN** the entity appears in a document's `autor` or in a cited source's
  `autor`
- **THEN** that document or source title is returned by
  `extraer_obras_de_metadatos`

#### Scenario: author variants are matched in metadata works
- **WHEN** the entity is "Murray N. Rothbard" and a document lists "Murray
  Rothbard" in `autor`, or the entity is "Ludwig Mises" and a document lists
  "Ludwig von Mises"
- **THEN** that document's title is returned by `extraer_obras_de_metadatos`

#### Scenario: generic titles are not works
- **WHEN** a document whose `titulo` is `Título del documento` lists the entity
  in `autor`
- **THEN** `extraer_obras_de_metadatos` does not include that title

#### Scenario: generic LLM titles are discarded
- **WHEN** the LLM returns `Título del documento` as a work
- **THEN** that title is not part of the works section, no warning is shown and
  the section does not count as a failure

#### Scenario: LLM works by another author are discarded
- **WHEN** the knowledge base has a document titled `Monarquía, Democracia y
  Orden natural` authored by Hans-Hermann Hoppe and the LLM returns it as a
  work of Mises
- **THEN** that title is discarded while works attributable to Mises are kept

#### Scenario: unverifiable LLM works are kept
- **WHEN** an LLM work's title does not match any document title in the
  knowledge base
- **THEN** the work is kept because its authorship cannot be disproved

#### Scenario: works from documents without author are kept
- **WHEN** an LLM work's title matches a document that has no `autor`
- **THEN** the work is kept because authorship cannot be verified

#### Scenario: LLM and metadata works are merged without duplicates
- **WHEN** the metadata already contains a work that the LLM also returns
- **THEN** the work appears once, marked `origen: metadatos`

#### Scenario: translations of the same book are collapsed
- **WHEN** the merged works list has at least 5 entries that include "LA ÉTICA
  DE LA LIBERTAD" and "The Ethics of Liberty", and the LLM reports them as
  duplicates
- **THEN** only one of the two remains in the works section and the order of
  the remaining entries is preserved

#### Scenario: fewer than five works skip the LLM call
- **WHEN** the merged works list has 4 or fewer entries
- **THEN** no deduplication LLM call is made and the list is returned unchanged

#### Scenario: metadata wins over the LLM translation
- **WHEN** a duplicate pair contains a work with `origen: metadatos` and another
  with `origen: ia`
- **THEN** the entry with `origen: metadatos` is kept

#### Scenario: a deduplication failure keeps the works
- **WHEN** the deduplication call raises an error or returns invalid JSON
- **THEN** the works list is left unchanged, a yellow warning is shown and the
  exit code is not affected
