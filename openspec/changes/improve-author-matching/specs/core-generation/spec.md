## MODIFIED Requirements

### Requirement: profile generation MUST find entity mentions
`buscar_menciones` MUST search every `.md` file in `00_inbox/` and `10_docs/`
for the entity name in both frontmatter (titulo, autor, tags, conceptos,
resumen and fuentes titles) and the document body, using case- and
accent-insensitive matching with word boundaries ("Luis" MUST NOT match
"Luisa"). Matching MUST also ignore middle initials and common name particles
("von", "de", "del", "la", "el", "y", "van", "der", "los", "las"), so "Murray
Rothbard" MUST find "Murray N. Rothbard" and "Ludwig Mises" MUST find "Ludwig
von Mises", and hyphens and whitespace between name tokens MUST be equivalent.
Mentions MUST be grouped per document with a count and up to 2 excerpt snippets
of the surrounding text.

#### Scenario: mentions in metadata and body are grouped per document
- **WHEN** the entity appears in one document's body and another document's
  `autor`
- **THEN** both documents are returned, each with its explicit mention count

#### Scenario: a partial name does not match a longer word
- **WHEN** the entity is "Luis" and a body contains "Luisa"
- **THEN** that occurrence is not recorded as a mention

#### Scenario: accents and case do not hide a mention
- **WHEN** the entity is "Mises" and the body writes "MISES" or the entity is
  "cálculo económico" and the body writes "Calculo Economico"
- **THEN** the mention is detected

#### Scenario: initials and particles do not hide a mention
- **WHEN** the entity is "Murray Rothbard" and a document lists "Murray N.
  Rothbard" in `autor`, or the entity is "Ludwig Mises" and the body writes
  "Ludwig von Mises"
- **THEN** the mention is detected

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
`Untitled`, `Documento` or `Archivo`) MUST NOT become a work. The works section
MUST combine the
metadata works (base, `origen: metadatos`) with the LLM works (`origen: ia`)
without duplicating any work, comparing by slug key and keeping the metadata
entry on collision. Any final section content containing CJK characters MUST be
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

#### Scenario: LLM and metadata works are merged without duplicates
- **WHEN** the metadata already contains a work that the LLM also returns
- **THEN** the work appears once, marked `origen: metadatos`
