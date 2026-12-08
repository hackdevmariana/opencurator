# core-generation Specification

## Purpose
TBD - created by archiving change add-generate-glossary. Update Purpose after archive.
## Requirements
### Requirement: glossary generation MUST group concepts and build context
`generar_glosario` MUST read every `.md` file in `00_inbox/` and `10_docs/` and
group their `conceptos` by slug key (case- and accent-insensitive: "Socialismo"
and "socialismo" are the same term). The displayed term MUST be the most
frequent raw form across all documents; ties MUST be broken in favour of a form
starting with a capital letter. When several distinct forms exist, the entry
MUST show a `*(también aparece como: …)*` line listing the other forms. For
each term the context MUST include the titles, summaries and up to 2 excerpt
sentences of every document where the term appears (matched by slugified
sentence). Terms appearing in a single document MUST still be included.

#### Scenario: three mocked documents yield five unique terms
- **WHEN** three documents declare overlapping concept lists
- **THEN** the glossary contains exactly the unique terms in alphabetical order
  of their slug key

#### Scenario: case and accent variants collapse into one term
- **WHEN** three documents declare "Socialismo", "socialismo" and "socialismo"
- **THEN** a single term is displayed as `socialismo` with references to all
  three documents

#### Scenario: the displayed form prefers the most common variant
- **WHEN** "cálculo económico" appears twice and "Cálculo económico" once across
  documents
- **THEN** the heading is `### cálculo económico`

#### Scenario: a capitalised form wins ties
- **WHEN** "Socialismo" and "socialismo" appear the same number of times
- **THEN** the heading is `### Socialismo`

#### Scenario: variants are listed under the heading
- **WHEN** a term has more than one distinct declared form
- **THEN** a `*(también aparece como: …)*` line follows the heading listing the
  other forms

#### Scenario: a single-document concept is included
- **WHEN** a concept appears in only one document
- **THEN** the term is included in the glossary

### Requirement: each term MUST get an LLM definition
For each unique term the system MUST ask the injected LLM for a short definition
(2-3 sentences) based on the term's context, processing terms in alphabetical
order. A failure generating one term's definition MUST NOT abort the glossary:
the entry MUST be rendered with the placeholder `_(definición no disponible)_`
and the failure MUST be reported.

#### Scenario: a failing definition does not abort the glossary
- **WHEN** the LLM raises for one term but succeeds for the rest
- **THEN** the glossary is still produced, the failed term carries the
  placeholder definition, and the failure is reported

### Requirement: the glossary Markdown MUST use the agreed format
The glossary MUST be written to `_meta/glosario.md` with this structure:
`# Glosario`, a `Generado automáticamente el <ISO-8601 UTC>` line, `## Términos`,
then one `### <term>` section per term in alphabetical order containing the
definition, the marker `*(concepto en un solo documento)*` when the term appears
in exactly one document (and no marker otherwise), and a `**Referencias:**` list
of relative links from `_meta/` to each source document using the document title
as link text.

#### Scenario: relative links point at the source documents
- **WHEN** a term appears in a document under `00_inbox/` and another under
  `10_docs/`
- **THEN** its references are `../00_inbox/<file>.md` and
  `../10_docs/<file>.md`

#### Scenario: a single-document term carries the marker
- **WHEN** a term appears in exactly one document
- **THEN** the entry includes the line `*(concepto en un solo documento)*`

#### Scenario: a multi-document term carries no marker
- **WHEN** a term appears in two or more documents
- **THEN** the entry does not include the single-document marker

### Requirement: glossary definition prompts MUST request Spanish-only answers
The prompt used to request a term definition MUST instruct the model to answer
only in Spanish, explicitly forbidding the use of other languages.

#### Scenario: the definition prompt contains the language instruction
- **WHEN** a definition prompt is built for a term
- **THEN** it contains the instruction to respond only in Spanish and not to use
  other languages

### Requirement: definitions containing CJK characters MUST be rejected
A definition containing CJK characters MUST be rejected after cleaning: if it
holds Han ideographs, hiragana/katakana or hangul, the term MUST use the
`_(definición no disponible)_` placeholder and the failure MUST be reported,
without an additional language-specific retry.

#### Scenario: a Chinese definition falls back to the placeholder
- **WHEN** the LLM returns a definition containing Chinese characters such as
  "市场竞争对于企业"
- **THEN** the term uses the placeholder definition and counts as a failure

#### Scenario: a Spanish definition is accepted
- **WHEN** the LLM returns a Spanish definition without CJK characters
- **THEN** the definition is stored for the term

### Requirement: glossary context MUST be truncated to 2000 characters
Before sending a definition prompt, the context built for a term MUST be
truncated to at most 2000 characters. When truncation happens, the string MUST
end with `... [contexto truncado]` and the total length, marker included, MUST
NOT exceed 2000 characters. The same limit MUST apply to the minimal context
used for retries.

#### Scenario: a 5000-character context is cut to the limit
- **WHEN** a term's built context is 5000 characters long
- **THEN** the context sent to the LLM is at most 2000 characters and ends with
  `... [contexto truncado]`

#### Scenario: a short context is left untouched
- **WHEN** a term's built context is shorter than the limit
- **THEN** it is sent unchanged, without the truncation marker

### Requirement: short definitions MUST be retried with minimal context
The glossary MUST retry a definition exactly once with a minimal context when
the cleaned response is shorter than 20 characters (including an empty one).
The minimal context MUST contain only the documents' titles and summaries,
without body excerpts. If the retried definition is also shorter than 20
characters, the term MUST use the `_(definición no disponible)_` placeholder and
be reported as a failure. No third attempt is made.

#### Scenario: empty first answer is retried with a minimal context
- **WHEN** the LLM returns an empty definition for the full context
- **THEN** a second call is made whose context contains only titles and
  summaries, and its definition is stored when valid

#### Scenario: two short answers fall back to the placeholder
- **WHEN** both the full-context and the minimal-context answers are shorter
  than 20 characters
- **THEN** the term uses the placeholder and counts as a failure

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

### Requirement: the profile Markdown MUST use the agreed format
`_meta/perfiles/<slug>.md` MUST start with a YAML frontmatter block delimited by
`---` containing `entidad`, `generado` (ISO-8601 UTC) and an `obras` list where
each work has a `titulo` and an `origen` of either `ia` or `metadatos`, followed
by `# Perfil: <entidad>`, a `Generado automáticamente el <ISO-8601 UTC>` line
and the sections `## Resumen`, `## Ideas clave / Contribuciones`,
`## Obras mencionadas` and `## Referencias` in that order, where each reference
link resolves relative to `_meta/perfiles/` (e.g. `../../00_inbox/<file>.md`),
uses the document title as link text and shows the mention count. When no works
are available the `obras` list MUST be empty.

#### Scenario: relative links resolve from _meta/perfiles
- **WHEN** the entity appears in documents of both `00_inbox/` and `10_docs/`
- **THEN** every reference resolves relative to `_meta/perfiles/` and includes
  the mention count

#### Scenario: works declare their origin in YAML
- **WHEN** at least one work is available
- **THEN** the frontmatter lists each work with `titulo` and `origen` equal to
  `ia` for LLM works and `metadatos` for metadata works, and the Markdown body
  starts with `# Perfil:` right after the frontmatter

