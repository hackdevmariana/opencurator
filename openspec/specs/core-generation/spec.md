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
are available the `obras` list MUST be empty. The frontmatter MAY include an
optional `variantes` list of alternative author spellings used to normalize
author names; profiles without `variantes` MUST remain conformant. When a
profile is regenerated over an existing file, a previously declared `variantes`
list MUST be preserved in the new frontmatter.

#### Scenario: relative links resolve from _meta/perfiles
- **WHEN** the entity appears in documents of both `00_inbox/` and `10_docs/`
- **THEN** every reference resolves relative to `_meta/perfiles/` and includes
  the mention count

#### Scenario: works declare their origin in YAML
- **WHEN** at least one work is available
- **THEN** the frontmatter lists each work with `titulo` and `origen` equal to
  `ia` for LLM works and `metadatos` for metadata works, and the Markdown body
  starts with `# Perfil:` right after the frontmatter

#### Scenario: profiles without variantes are conformant
- **WHEN** a profile whose frontmatter has no `variantes` key is parsed
- **THEN** it is accepted as a valid profile

#### Scenario: variantes is declared in the frontmatter
- **WHEN** a profile declares `variantes` with alternative spellings
- **THEN** the frontmatter keeps that list and the rest of the format is
  unchanged

#### Scenario: regeneration preserves variantes
- **WHEN** `oc generate profile` regenerates a profile whose existing file
  declares `variantes`
- **THEN** the new frontmatter still contains the same `variantes` list

### Requirement: quote extraction MUST verify every quote against a document body
`core.generation.quotes` MUST expose a frozen `Cita` dataclass with fields
`texto`, `documento_id`, `documento_titulo`, `ruta` and `autor: str | None`
(the document's first `autor`, or None when it has none).
`verificar_cita_textual(cita, cuerpo)` MUST normalize both strings by
collapsing every run of whitespace (spaces, tabs and newlines) into a single
space and trimming the ends, and MUST return True exactly when the normalized
`cita` occurs as a substring of the normalized `cuerpo`; case, accents and
punctuation MUST be compared literally, so a paraphrase or a case- or
accent-altered quote MUST fail. `extraer_citas_libro(base, id_documento, llm)`
MUST resolve the document by exact id or file stem — raising
`FileNotFoundError` when no document matches — MUST split the body into
chunks of about 10,000 characters with a 1,000-character overlap (shorter
bodies MUST be a single chunk) and MUST ask the injected `LLMProvider` up to
three times per chunk for that fragment's most important quotes as a JSON
array of strings, retrying only when the answer cannot be parsed or contains
no candidate meeting the minimum length; it MUST collect the candidates,
verify each against the COMPLETE
document body with `verificar_cita_textual`, MUST drop duplicates whose
normalized text was already kept, and MUST return at most the first 15
verified quotes (all of them when fewer) in discovery order, each as a `Cita`
carrying the document's id, title, path and first author; paraphrased or
invented quotes MUST be dropped silently and an empty result MUST be an empty
list, not an error. Both extractors MUST recover the list from a pure JSON
array, from JSON inside a Markdown code fence, from JSON surrounded by
explanatory text, from a single object with a `texto` key, from an object
wrapping the array (e.g. `{"citas": …}`) and from a bare list of quoted
strings; book candidates MAY be plain strings or objects with a `texto` key,
and when nothing can be recovered the extractor MUST raise `ValueError`
instead of returning an empty list. Both extractors MUST strip leading and
trailing ellipsis markers (`…`/`...`) copied from truncated snippets and MUST
discard candidates with fewer than 15 words OR fewer than 80 characters
BEFORE verification.
`extraer_citas_tema(base, tema, llm)` MUST search the
project with `buscar_documentos(base, tema)`, take at most the first 20
results, ask the injected LLM up to three times for the most important
quotes about the tema — each attributed to one of the listed document ids as
a JSON array of `{"texto": …, "documento_id": …}` objects — retrying only
while no quote has verified or the answer cannot be parsed; it MUST ignore
quotes attributed to ids outside the result set, MUST attribute each quote
without a valid `documento_id` to the first result whose normalized snippet
contains it (dropping it when no snippet does), MUST resolve each remaining
document with `leer_documento`, MUST keep only quotes passing
`verificar_cita_textual` against that document's body, MUST drop duplicates
whose normalized text was already kept, and MUST return an empty list without
calling the LLM when the search finds nothing. LLM errors MUST propagate
immediately and JSON parse errors MUST propagate after the final attempt,
rather than being swallowed.

#### Scenario: a literal quote passes and a paraphrase fails
- **WHEN** the body contains `la acción humana es el punto de partida`
- **THEN** `verificar_cita_textual` returns True for that text (even written with a newline instead of spaces) and False for a reworded version of it

#### Scenario: case and accents are compared literally
- **WHEN** the body contains `acción` and the cita is `Accion`
- **THEN** `verificar_cita_textual` returns False

#### Scenario: book mode keeps only verified quotes
- **WHEN** the LLM returns three quotes for a document body and only two appear literally in it
- **THEN** `extraer_citas_libro` returns exactly those two `Cita` records with the document's id, title, path and first author

#### Scenario: a long body is extracted chunk by chunk
- **WHEN** a document body exceeds 10,000 characters
- **THEN** `extraer_citas_libro` makes one LLM call per overlapping chunk and verifies every returned candidate against the complete body

#### Scenario: long bodies cap the result at fifteen quotes
- **WHEN** the chunk calls return more than fifteen distinct verified quotes
- **THEN** `extraer_citas_libro` returns the first fifteen in discovery order

#### Scenario: book mode fails for an unknown document
- **WHEN** `extraer_citas_libro` is called with an id that matches no document
- **THEN** it raises `FileNotFoundError`

#### Scenario: topic mode verifies each quote against its own document
- **WHEN** the search returns two documents and the LLM attributes one quote to each
- **THEN** each quote is verified against the body of its attributed document and unattributable or unverified quotes are dropped

#### Scenario: topic mode with no search results does not call the LLM
- **WHEN** `buscar_documentos` returns no results for the tema
- **THEN** `extraer_citas_tema` returns an empty list and the LLM is never called

#### Scenario: an LLM failure propagates
- **WHEN** the injected LLM raises during extraction
- **THEN** the exception reaches the caller instead of being converted into an empty result

#### Scenario: answers wrapped in code fences or prose are recovered
- **WHEN** the LLM answers with a JSON array inside a Markdown code fence, or with explanatory text before and after the array
- **THEN** both extractors recover the same quotes they would from a pure JSON array

#### Scenario: an unparseable answer raises instead of returning no quotes
- **WHEN** the LLM answers with text that contains neither a JSON array nor quoted strings
- **THEN** the extractor raises `ValueError` instead of returning an empty list

#### Scenario: quotes without an id are attributed by snippet
- **WHEN** topic mode receives a bare array of quote strings
- **THEN** each quote is attributed to the first search result whose snippet contains it, and quotes matching no snippet are dropped

#### Scenario: too-short candidates are discarded
- **WHEN** a candidate has fewer than 15 words or fewer than 80 characters
- **THEN** it is dropped before verification in both modes

#### Scenario: ellipsis markers from truncated snippets are stripped
- **WHEN** the LLM copies a quote that starts or ends with the `…` markers of a truncated search snippet
- **THEN** the markers are removed and the remaining literal text is verified against the full body

#### Scenario: an unparseable answer is retried before failing
- **WHEN** every LLM answer about a tema cannot be parsed into a list
- **THEN** the extractor retries up to three times and then raises `ValueError`

#### Scenario: topic mode retries until a quote verifies
- **WHEN** the first answer about a tema contains only an unverifiable paraphrase and a later answer contains a literal quote
- **THEN** `extraer_citas_tema` returns the verified quote from the later answer

### Requirement: document splitting MUST detect section boundaries and write chapter files
`core.generation.split` MUST expose a frozen `PuntoDivision` dataclass with
fields `posicion` (character offset into the body) and `titulo_seccion`.
`detectar_secciones(cuerpo, estrategia, *, llm=None, patron=None)` MUST return
the division points in ascending position order. With `estrategia="heuristica"`
MUST scan the body line by line, case-insensitively, using the default patterns
`^Capítulo \d+`, `^## .+` and `^PARTE [\dIVXLCDM]+` (so `PARTE II` matches),
where a custom `patron` REPLACES those defaults (an invalid regex MUST raise
`ValueError`) and the reported position MUST be the offset of the matching
line's start. With `estrategia="llm"` MUST build a candidate index with the
patterns in force; if the index is non-empty it MUST ask the injected
`LLMProvider` exactly once for a JSON array of the candidate positions to keep
(ignoring unknown or non-numeric positions), and if the index is empty it MUST
send the first 5,000 characters as numbered lines and ask for a JSON array of
line numbers mapped back to offsets; LLM errors and JSON parse errors MUST
propagate. `detectar_secciones_desde_indices(cuerpo, titulos)` MUST locate
every title of a human-provided index in the body and return the points sorted
by ascending position: both sides MUST be normalized with `casefold`,
diacritic removal and whitespace runs collapsed to a single space, and the
reported position MUST be the offset of the match in the ORIGINAL body. For
each title the FIRST occurrence whose match ends at the end of a physical line
(only whitespace between the match and the line break) MUST be chosen, with
fallback to the first free occurrence when no occurrence closes a line. A
title absent from the body MUST be skipped, an empty `titulos` list MUST
return an empty list, a title repeated in `titulos` MUST yield a single point
(first line wins) and `titulo_seccion` MUST carry the index title as written
(trimmed), never the body text. `dividir_en_capitulos(base, id_documento,
estrategia, *, llm=None, patron=None, salida=None, titulos_indice=None)` MUST
resolve the document by exact id or file stem —
raising `FileNotFoundError` when no document matches — MUST remove the
generated `# <titulo>` heading at the top of the body (so it does not become a
chapter), MUST detect the points — through `detectar_secciones` normally, or
through `detectar_secciones_desde_indices` when `titulos_indice` is not None,
in which case `estrategia`, `llm` and `patron` MUST NOT be used for detection —
and MUST return an empty list when no point
is detected; when the first point lies after position 0 it MUST prepend a
synthetic point at position 0 titled with the document's title so the preamble
becomes the first chapter. It MUST slice
the body at the points, MUST create the chapter folder (`salida` when given,
otherwise the document's own directory plus its `id`) with `exist_ok=True`,
and MUST write one `cap-NN.md` file per non-empty chapter (numbers
zero-padded from 01) whose frontmatter inherits the original metadata and
overrides `id` (`<id>-cap-NN`), `titulo` (`"<titulo> — <titulo_seccion>"`, or
the original title when they coincide), `fecha_modificacion` (current UTC
time), `hash_cuerpo` (`None`), `revision` (reset to the `borrador` defaults),
`libro_original` (the original id) and `numero_capitulo` (the 1-based number).
It MUST return the written paths in chapter order.

#### Scenario: the heuristic finds the documented patterns
- **WHEN** a body contains `Capítulo 1: …`, a `## Subsección` line and `PARTE II …`
- **THEN** `detectar_secciones` returns three points, each positioned at the start of its line

#### Scenario: a custom pattern replaces the defaults
- **WHEN** `detectar_secciones` runs with `patron="^Libro \\d+"` on a body that also contains `## …` headings
- **THEN** only the `Libro` lines are reported

#### Scenario: an invalid custom pattern raises ValueError
- **WHEN** `patron` is `"["`
- **THEN** `detectar_secciones` raises `ValueError`

#### Scenario: the LLM strategy chooses among candidates
- **WHEN** `estrategia="llm"` is used with a non-empty candidate index and the injected LLM answers `[120, 480]`
- **THEN** the result contains exactly the points at positions 120 and 480 (unknown positions are ignored)

#### Scenario: the LLM strategy falls back to numbered lines
- **WHEN** the candidate index is empty and the injected LLM answers with line numbers for the first 5,000 characters
- **THEN** the returned positions are the offsets of those lines in the full body

#### Scenario: no detected sections means no chapters
- **WHEN** `dividir_en_capitulos` finds no division points
- **THEN** it returns an empty list and writes no file

#### Scenario: an unknown document raises FileNotFoundError
- **WHEN** `dividir_en_capitulos` is called with an id that matches no document
- **THEN** it raises `FileNotFoundError`

#### Scenario: the preamble becomes the first chapter
- **WHEN** the first detected heading starts after position 0
- **THEN** chapter 1 covers the text from position 0 and its title carries the original document title

#### Scenario: chapter files inherit metadata with overrides
- **WHEN** a split writes `cap-02.md` from a verified original
- **THEN** the file has `id: <id>-cap-02`, `libro_original: <id>`, `numero_capitulo: 2`, `hash_cuerpo: null`, a `borrador` revision and the original `autor`/`fuentes`/`tipo`

#### Scenario: index titles drive the cuts in a flattened body
- **WHEN** `detectar_secciones_desde_indices` receives a body with no `##` headings whose plain lines contain every title
- **THEN** one point per title is returned at the offset of that line, sorted by position, each titled with the index line

#### Scenario: a title found only in a table of contents is skipped
- **WHEN** the body contains the TOC line `CAPÍTULO 1. LA ACCIÓN … ......... 3` before the real heading `CAPÍTULO 1. LA ACCIÓN …` at a line end
- **THEN** the point is positioned at the real heading, not at the TOC entry

#### Scenario: titles match across case, accents and line breaks
- **WHEN** the index says `Capítulo I. La acción` and the body holds `CAPÍTULO I. LA ACCIÓN` wrapped over two lines
- **THEN** a single point is returned at the start of the wrapped title

#### Scenario: an absent index title yields no point
- **WHEN** one of the index titles does not occur in the body
- **THEN** `detectar_secciones_desde_indices` returns no point for it while keeping the points for the titles that do occur

#### Scenario: no index title matches means no points
- **WHEN** none of the index titles occurs in the body (or `titulos` is empty)
- **THEN** the result is an empty list and `dividir_en_capitulos` writes nothing

#### Scenario: a duplicated index title yields a single point
- **WHEN** the same title appears twice in `titulos` and occurs once in the body
- **THEN** exactly one point is returned

### Requirement: quote extraction MUST prefer existing chapter folders
`extraer_citas_libro` MUST check for a chapter folder next to the resolved
document (`<directorio del original>/<id>/` containing at least one `.md`
file). When it exists, MUST process the chapters in `numero_capitulo` order
(filename order as a fallback), running the existing chunk loop per chapter
and verifying every candidate against that chapter's own body, with a single
global dedupe and the same 15-quote cap. When the folder is missing or empty,
MUST fall back to the current behaviour: chunk the complete original body.
Both paths MUST keep dropping unverified quotes silently and MUST keep
propagating LLM errors.

#### Scenario: quotes are extracted chapter by chapter
- **WHEN** the document has a chapter folder with two chapter files
- **THEN** the LLM is called once per chapter chunk in chapter order and every quote is verified against the body of the chapter it came from

#### Scenario: a missing chapter folder falls back to chunking
- **WHEN** no chapter folder exists next to the document
- **THEN** `extraer_citas_libro` chunks the complete body exactly as before

#### Scenario: an empty chapter folder falls back to chunking
- **WHEN** the chapter folder exists but contains no `.md` files
- **THEN** `extraer_citas_libro` chunks the complete body exactly as before

### Requirement: relation analysis MUST propose typed links between documents
The `core.generation.relations` module MUST expose `RelacionPropuesta`, a frozen
dataclass with fields `origen: str`, `destino: str`, `tipo: str`,
`justificacion: str` and `confianza: float`, and the pure function
`analizar_relaciones(base: Path, llm: LLMProvider, min_confianza: float = 0.7,
candidatos: list[ParCandidato] | None = None, progreso: Callable[[int, int], None] | None = None)
-> list[RelacionPropuesta]` with no Rich/Typer dependency. It MUST raise
`FileNotFoundError` (the `oc init` message) when neither `00_inbox/` nor
`10_docs/` exists, and MUST raise `ValueError` when `min_confianza` is outside
`[0.0, 1.0]` — in both cases before calling the LLM.

With `candidatos=None` (the default) it MUST behave exactly as before: walk the
documents returned by `listar_documentos` (ordered by id); for each document
the summary sent to the LLM MUST be the frontmatter `resumen` field, or the
first 500 words of the Markdown body when `resumen` is absent or empty; a
project with zero documents MUST return `[]` without calling the LLM; and it
MUST make exactly one `llm.generar` call whose Spanish prompt lists every
document id with its summary and asks for a JSON array of objects with the
fields `origen`, `destino`, `tipo` (one of the seven canonical types),
`justificacion` (1-2 frases) and `confianza` (0.0 a 1.0).

With `candidatos` a list of `ParCandidato` records it MUST first validate that
every candidate's `origen` and `destino` are document ids of the project and
MUST raise `ValueError` naming the unknown ids before any LLM call; an empty
list MUST return `[]` without calling the LLM. It MUST then make exactly one
`llm.generar` call per candidate, in the given order, with a Spanish prompt
that presents `Documento A (<origen>)` and `Documento B (<destino>)` using the
same summary rule (frontmatter `resumen`, else the first 500 words of the
body), lists the candidate's `señales` rendered readably (one `clave: valor`
line per signal, list values joined with `", "`) and asks for a single JSON
object with the fields `tipo` (one of the seven canonical types),
`justificacion` (1-2 frases) and `confianza` (0.0 a 1.0), stating that `tipo`
MUST be exactly one of the seven listed words; before each call it MUST invoke
`progreso(indice, total)` when that callback is given. Each candidate's answer
MUST be recovered the way quote extraction recovers JSON (code fences,
surrounding prose, a wrapper object, or a single object wrapped into a
one-element array) and MUST raise `ValueError` when nothing can be recovered;
`origen` and `destino` of the resulting proposal MUST always come from the
candidate (any ids present in the answer are ignored), and an answer of `[]`
MUST produce no proposal for that candidate without raising.

In candidate mode, after an answer has been recovered and before the
`RelacionPropuesta` is constructed, the function MUST rewrite the recovered
`justificacion`: every literal occurrence of `Documento A` MUST be replaced
with the origin document's `titulo` and every literal occurrence of
`Documento B` with the destination document's `titulo`, both resolved with
`leer_metadatos`. The substitution MUST be case-sensitive and exact (plain
string replacement, no regular expressions), applied to the already-recovered
justification, and the titles MUST be used verbatim. In the default
whole-library mode (`candidatos=None`) this rewrite MUST NOT be applied,
because no single origen/destino pair is known per answer.

In both modes each element MUST become a `RelacionPropuesta`; elements missing
required fields or with a non-numeric `confianza` MUST be discarded. The
function MUST discard proposals whose `confianza` is below `min_confianza` or
outside `[0.0, 1.0]`, whose `tipo` is outside the canonical set, whose `origen`
or `destino` is not a document id of the project, where `origen` equals
`destino`, where an identical relation (same `destino` id and `tipo`) already
exists on the origin document (via `leer_relaciones`), and where the same
(origen, destino, tipo) triple was already proposed earlier — within one answer
or across candidate answers (first occurrence wins). It MUST return the
surviving proposals ordered by (`origen`, `destino`, `tipo`) and MUST NOT
modify any file.

#### Scenario: two valid proposals are returned in order
- **WHEN** the mocked LLM answers with two well-formed proposals above the threshold
- **THEN** both `RelacionPropuesta` records are returned, sorted by (origen, destino, tipo)

#### Scenario: a single-object answer becomes one proposal
- **WHEN** the LLM answers with one JSON object instead of an array
- **THEN** it is treated as a one-element array and the object is filtered like any other proposal

#### Scenario: an empty array returns no proposals
- **WHEN** the LLM answers with `[]`
- **THEN** `[]` is returned without raising

#### Scenario: a proposal below the threshold is discarded
- **WHEN** one proposal has confianza 0.5 and another 0.9 with `min_confianza=0.7`
- **THEN** only the 0.9 proposal is returned

#### Scenario: a non-numeric confianza is discarded
- **WHEN** an element carries `"confianza": "alta"`
- **THEN** that element is discarded and the valid ones are still returned

#### Scenario: an invalid tipo is discarded
- **WHEN** the LLM proposes `tipo: "relacionado_con"`
- **THEN** the proposal is discarded without raising

#### Scenario: unknown documents are discarded
- **WHEN** a proposal names an origen or destino that is not a project document id
- **THEN** the proposal is discarded

#### Scenario: a self-proposal is discarded
- **WHEN** origen and destino are the same document id
- **THEN** the proposal is discarded

#### Scenario: an existing relation is not proposed again
- **WHEN** the origin document already holds the same destino id and tipo (via `leer_relaciones`)
- **THEN** the proposal is discarded

#### Scenario: a triple repeated within one answer is kept once
- **WHEN** the LLM answers with the same (origen, destino, tipo) twice
- **THEN** only the first occurrence survives

#### Scenario: an unparseable answer raises instead of returning nothing
- **WHEN** the LLM answers with prose and no recoverable JSON
- **THEN** `ValueError` is raised (never an empty list)

#### Scenario: an empty project skips the LLM call
- **WHEN** the project has no documents
- **THEN** `[]` is returned and `llm.generar` is never called

#### Scenario: the prompt falls back to the first 500 words
- **WHEN** a document has no `resumen` in its frontmatter
- **THEN** the prompt contains the id followed by the first 500 words of the body

#### Scenario: an out-of-range min_confianza fails before any LLM call
- **WHEN** `min_confianza=1.5` is passed
- **THEN** `ValueError` is raised and the LLM is never called

#### Scenario: a missing project fails with oc init
- **WHEN** neither `00_inbox/` nor `10_docs/` exists
- **THEN** `FileNotFoundError` mentioning `oc init` is raised

#### Scenario: one LLM call is made per candidate
- **WHEN** `candidatos` holds two pairs
- **THEN** `llm.generar` is called exactly twice, once per pair

#### Scenario: the pair prompt carries both documents and their signals
- **WHEN** a candidate with `autor_compartido` and `cita_directa` is analysed
- **THEN** the prompt contains `Documento A (alfa)`, `Documento B (beta)` and one readable `clave: valor` line per signal

#### Scenario: the candidate supplies origen and destino
- **WHEN** the LLM answers `{"tipo": "apoya", "justificacion": "...", "confianza": 0.9}` without ids
- **THEN** the proposal uses the candidate's origen and destino

#### Scenario: an empty answer for one candidate does not stop the run
- **WHEN** the first candidate answers `[]` and the second answers a valid object
- **THEN** only the second candidate's proposal is returned

#### Scenario: an unknown candidate id fails before any LLM call
- **WHEN** a candidate names a document that does not exist in the project
- **THEN** `ValueError` naming the id is raised and `llm.generar` is never called

#### Scenario: progress is reported for every candidate
- **WHEN** a `progreso` callback is given with two candidates
- **THEN** it is invoked with `(1, 2)` and `(2, 2)`, before each call

#### Scenario: an empty candidate list skips the LLM
- **WHEN** `candidatos` is `[]`
- **THEN** `[]` is returned and `llm.generar` is never called

#### Scenario: candidate answers respect the threshold
- **WHEN** a candidate answer carries confianza 0.5 with `min_confianza=0.7`
- **THEN** no proposal is returned for that candidate and the run continues

#### Scenario: candidate justifications carry the real titles
- **WHEN** a candidate answer has `justificacion` "Documento A apoya a Documento B porque comparten tesis"
- **THEN** the returned proposal's `justificacion` contains the origin and destination titles and no literal `Documento A` or `Documento B`

#### Scenario: the whole-library mode does not rewrite justifications
- **WHEN** a `candidatos=None` answer contains `Documento A` inside a `justificacion`
- **THEN** that text is kept verbatim in the returned proposal

#### Scenario: the rewrite is case-sensitive and exact
- **WHEN** a candidate answer writes `documento a` in lower case inside the `justificacion`
- **THEN** it is not replaced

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

### Requirement: the profile variantes helpers MUST be pure functions
`core.generation.profile` MUST expose `generar_variantes_automaticas(nombre:
str) -> list[str]` returning the common mutations of a person name: the full
canonical name, the name with the initial of the second given name (when there
are at least two tokens), the name without the second given name (only when
more than one token remains), the surname alone, the lowercase and uppercase
forms of the canonical name, the lowercase form of the initial variant, and the
name without `PARTICULAS` particles. When the last token of the name matches a
blocked honorific, the surname-alone variant MUST be skipped and, when at least
three tokens remain, a compound surname variant made of the last two tokens
MUST be generated instead; the initial, without-second-given-name and
without-particles variants MUST be computed without the trailing honorific
(dropping a trailing comma left on the preceding token). Blocked honorifics are
`Jr.`, `Sr.`, `Dr.`, `II`, `III`, `IV`, `Esq.`, `PhD` and `MD`, compared
case-insensitively and ignoring a trailing dot on the token. Entries MUST be
stripped, empty results dropped, exact duplicates removed keeping the first
occurrence, and any generated entry whose case-insensitive form with trailing
dots removed equals a blocked honorific MUST be dropped from the result. The
canonical name itself is never rewritten. The result MUST be sorted
alphabetically with a case-insensitive key (stable). It MUST also expose
`mergear_variantes(existentes, nuevas) -> list[str]` which strips entries, drops
empty ones, removes case-insensitive duplicates among `existentes` keeping the
first occurrence, and drops any entry of `nuevas` whose case-insensitive form is
already present in the result, keeping exact duplicates within `nuevas` out
(first occurrence wins); existing variants win and order is preserved (existing
first, then new), so case-distinct forms generated automatically survive when
they do not collide with a declared variant. Both functions MUST be pure: no
filesystem access, no LLM calls, no clock. `renderizar_markdown` MUST merge the
variants received from the flags with the ones already declared in the
destination profile, and MUST keep the existing list unchanged when no new
variants are given.

#### Scenario: automatic variants cover common mutations
- **WHEN** `generar_variantes_automaticas("Joseph Alois Schumpeter")` is called
- **THEN** the result includes `Joseph Alois Schumpeter`, `Joseph A. Schumpeter`,
  `Joseph Schumpeter`, `Schumpeter`, `joseph alois schumpeter`,
  `JOSEPH ALOIS SCHUMPETER` and `joseph a. schumpeter`, with no exact
  duplicates and sorted case-insensitively

#### Scenario: automatic variants drop particles
- **WHEN** `generar_variantes_automaticas("Ludwig von Mises")` is called
- **THEN** the result includes `Ludwig Mises`

#### Scenario: a single-token name degrades gracefully
- **WHEN** `generar_variantes_automaticas("Platón")` is called
- **THEN** the result contains the canonical form and its case variants without
  raising an error and without duplicates

#### Scenario: merge keeps existing case and appends new variants
- **WHEN** `mergear_variantes(["Schumpeter"], ["schumpeter", "Prof. Schumpeter"])` is called
- **THEN** the result is `["Schumpeter", "Prof. Schumpeter"]`

#### Scenario: merge strips entries and preserves order
- **WHEN** `mergear_variantes([], [" b ", "", "a"])` is called
- **THEN** the result is `["b", "a"]`

#### Scenario: renderer merges flag variants with declared ones
- **WHEN** the destination profile declares `variantes: [Schumpeter]` and the
  renderer receives `Prof. Schumpeter` as new variants
- **THEN** the new frontmatter declares `Schumpeter` and `Prof. Schumpeter`

#### Scenario: renderer without new variants only preserves
- **WHEN** the renderer receives no new variants and the destination profile
  declares `variantes`
- **THEN** the new frontmatter keeps exactly the same list

#### Scenario: honorifics are never standalone variants
- **WHEN** `generar_variantes_automaticas("Roy A. Childs, Jr.")` is called
- **THEN** the result contains `Childs, Jr.` and `Roy Childs` and does not
  contain `Jr.` nor any other entry whose normalized form equals a blocked
  honorific

#### Scenario: the honorific comparison tolerates missing dots
- **WHEN** `generar_variantes_automaticas("Roy A. Childs Jr")` is called
- **THEN** the result does not contain `Jr` as a standalone variant and it does
  contain `Childs Jr`

#### Scenario: an unblocked surname survives
- **WHEN** `generar_variantes_automaticas("David S. D'Amato")` is called
- **THEN** the result contains `D'Amato`

### Requirement: profile merging MUST detect and unify duplicated author profiles
`core.generation.profile_merger` MUST expose
`detectar_duplicados(perfiles_dir)`, which reads the `*.md` profiles in
deterministic order and returns the groups of duplicates (one primary plus one
or more secondaries) together with the names of the profiles it could not
parse. Each profile is described by its frontmatter `entidad` and optional
`variantes`, normalized with the shared `normalizar_autor` helper; two
profiles are duplicates when the normalized entity of one equals the normalized
entity or any normalized variant of the other, in either direction. Groups MUST
be the connected components of those pairs, ordered deterministically. The
primary of a group MUST be the profile with the longest file slug, ties broken
by the largest body content.

It MUST also expose `fusionar_perfiles(grupo) -> PerfilFusionado`, which returns
the merged Markdown **without writing or deleting anything**: the frontmatter
keeps the primary `entidad` and `generado`, merges the `variantes` lists with
`mergear_variantes` and unions the `obras` lists deduplicated by
`slugificar(titulo)` keeping the primary entry on collision; the body sections
come from the primary unchanged, and `## Referencias` combines the primary and
secondary references deduplicated by link.

Neither function MAY write, delete or rename files.

#### Scenario: duplicates are detected through variants
- **WHEN** one profile declares entity `Mises` and another declares entity
  `Ludwig von Mises` with the variant `Mises`
- **THEN** `detectar_duplicados` returns a single group containing both

#### Scenario: normalization ignores accents, case and particles
- **WHEN** one profile declares entity `Ludwig von Mises` and another declares
  the variant `ludwig mises`
- **THEN** both profiles are considered duplicates

#### Scenario: chained similarities form one group
- **WHEN** profile A matches B and B matches C but A does not match C directly
- **THEN** the three profiles are returned in a single group

#### Scenario: the primary is the longest slug
- **WHEN** a group contains `mises.md` and `ludwig-von-mises.md`
- **THEN** `ludwig-von-mises.md` is the primary

#### Scenario: the primary breaks ties by body content
- **WHEN** two files of a group have slugs of equal length
- **THEN** the one with the largest body is the primary

#### Scenario: variants are merged without duplicates
- **WHEN** the primary declares `variantes: [Mises]` and the secondary
  `variantes: [mises, Ludwig Mises]`
- **THEN** the merged profile declares `Mises` and `Ludwig Mises` once each

#### Scenario: works are merged by title
- **WHEN** both profiles list the same work title and each lists one unique work
- **THEN** the merged frontmatter lists exactly two works, without duplicates

#### Scenario: the body is preserved and references are combined
- **WHEN** a group is merged
- **THEN** the primary `Resumen`, `Ideas clave / Contribuciones` and
  `Obras mencionadas` sections are byte-for-byte identical and `## Referencias`
  contains the union of both reference lists without repeated links

#### Scenario: merging never touches the filesystem
- **WHEN** `detectar_duplicados` and `fusionar_perfiles` run
- **THEN** every profile file keeps its original content and no file is
  created, deleted or renamed

#### Scenario: unparseable profiles are reported by name
- **WHEN** a file in `perfiles_dir` has no valid frontmatter or no `entidad`
- **THEN** it is not part of any group and its name is returned in the skipped
  list

### Requirement: the core MUST count profile mentions and update references
`core.generation.enrichment` MUST expose
`contar_referencias(entidad, variantes, documentos)` and
`aplicar_referencias(texto, referencias, base)`, two functions that never write
files, never rename or delete anything and never call an LLM.
`contar_referencias` MUST combine the entity and every declared variant into a
**single word-boundary pattern** built with the shared author-name
normalization, so a span covered by two names is counted once; it MUST count
occurrences in the document frontmatter fields and body, case- and
accent-insensitively, and `Mises` MUST NOT match inside `promises`. It MUST
return one frozen `ReferenciaContada` per document with at least one mention,
carrying `ruta`, `titulo` and `conteo`, sorted by count descending, then title
ascending, then path. `aplicar_referencias` MUST return the profile text with
only the `## Referencias` section rebuilt: existing references are matched by
their relative link path, an existing reference MUST have its counter refreshed
instead of being duplicated, a reference whose document has no current mentions
MUST be kept with its previous counter, lines that do not parse as references
MUST be preserved verbatim after the sorted ones, new lines MUST use the same
format as profile rendering (`- [Título](ruta_relativa) · N menciones`, title
truncated at 60 characters) and the whole section MUST be ordered by count
descending. The frontmatter and the rest of the body MUST be preserved byte for
byte; when the profile has no `## Referencias` section it MUST be appended at
the end.

#### Scenario: mentions are counted through variants
- **WHEN** `contar_referencias` receives entity `Ludwig von Mises`, variant
  `Mises` and a document whose body only says `Mises`
- **THEN** that document is returned with its mention count

#### Scenario: word boundaries are respected
- **WHEN** a document only contains the word `promises` and the entity is `Mises`
- **THEN** the document is not returned

#### Scenario: a span covered by two names is counted once
- **WHEN** the entity is `Ludwig von Mises`, the variant is `Mises` and the body
  contains `Ludwig von Mises` once and a standalone `Mises` once
- **THEN** the document count is `2`, not `3`

#### Scenario: an existing counter is refreshed without duplication
- **WHEN** the profile already contains `- [Doc](../../10_docs/doc.md) · 9 menciones`
  and the new count for that path is `2`
- **THEN** the rebuilt section has one line for that path with `· 2 menciones`

#### Scenario: a reference without current mentions is preserved
- **WHEN** a document has a reference line in the profile but no mentions in the
  corpus
- **THEN** the line is kept with its previous counter

#### Scenario: unparseable lines are preserved
- **WHEN** the section contains a line that is not a reference link
- **THEN** the line is kept verbatim after the sorted references

#### Scenario: the section is ordered by count descending
- **WHEN** two documents have 5 and 2 mentions
- **THEN** the 5-mention reference precedes the 2-mention one

#### Scenario: frontmatter and body are preserved byte for byte
- **WHEN** `aplicar_referencias` rebuilds a profile
- **THEN** the frontmatter and every section other than `## Referencias` are
  identical to the input, and no file is written

### Requirement: the core MUST package and unpackage profiles
`core/generation/packaging.py` MUST be the single implementation of profile packaging, exposing `empaquetar_perfiles(rutas, output, strip_refs)` and `desempaquetar_perfiles(archivo, destino)`; the CLI MUST NOT embed tar or merge logic. `empaquetar_perfiles` MUST write a `.tar.gz` whose root holds a `manifest.json` (with `formato: "opencurator-perfiles"`, `version`, an ISO-8601 UTC `fecha_creacion` and a `perfiles` list of `{archivo, entidad}`)
plus one `<slug>.md` per selected profile; when `strip_refs` is true it MUST
replace only the body of the `## Referencias` section with
`_(Las referencias se generarán al ejecutar oc enrich-profiles en esta wiki)_`
keeping the heading and every other byte, otherwise profiles MUST be added
byte-identical, and the source files MUST NOT be modified. It MUST create
missing parent directories of `output` and return a frozen result dataclass.
`desempaquetar_perfiles` MUST validate everything before writing anything: the
manifest must be present, well-formed JSON declaring exactly the `.md`
entries, and every entry must be a relative `.md` path with no `..`, no
absolute path, no symlink and no duplicate — otherwise it MUST raise
`ValueError`. It MUST write new profiles to `destino` as-is; for existing
destinations it MUST write the merged content — `variantes` via
`mergear_variantes(existing, incoming)` with existing entries winning, `obras`
unioned by `slugificar(titulo)` with the existing entry winning — while the
existing body, references included, MUST be preserved byte for byte, and
content that would be byte-identical MUST NOT be rewritten. Both functions MUST
raise `ValueError` on invalid input instead of returning an empty result.

#### Scenario: the package holds profiles and a manifest
- **WHEN** `empaquetar_perfiles` is called with two profile paths
- **THEN** the `.tar.gz` contains both `<slug>.md` files and a `manifest.json`
  whose `perfiles` lists both entries with their `entidad` and a
  `fecha_creacion` timestamp

#### Scenario: stripping empties only the references section
- **WHEN** `empaquetar_perfiles` is called with `strip_refs=True` on a profile
  with curated sections and reference lines
- **THEN** the packaged copy keeps the frontmatter and every section byte for
  byte except `## Referencias`, which holds only the placeholder, and the
  source file is unchanged

#### Scenario: unpacking writes new profiles byte-identical
- **WHEN** `desempaquetar_perfiles` targets a directory without that profile
- **THEN** the written file is byte-identical to the packaged one

#### Scenario: unpacking merges into an existing profile without touching its body
- **WHEN** `desempaquetar_perfiles` targets an existing local profile with its
  own variantes, obras and references
- **THEN** the written file keeps the local body byte for byte, unions obras by
  slug with the local entry winning, and merges variantes with the local forms
  winning

#### Scenario: unsafe archive entries are rejected
- **WHEN** the archive contains a member named `../evil.md`
- **THEN** `ValueError` is raised and nothing is written to `destino`

#### Scenario: a missing manifest is rejected
- **WHEN** the archive has no `manifest.json`
- **THEN** `ValueError` is raised and nothing is written to `destino`

