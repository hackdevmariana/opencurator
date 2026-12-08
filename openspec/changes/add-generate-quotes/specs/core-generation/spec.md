## ADDED Requirements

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
