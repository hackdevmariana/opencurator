## ADDED Requirements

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
propagate. `dividir_en_capitulos(base, id_documento, estrategia, *, llm=None,
patron=None, salida=None)` MUST resolve the document by exact id or file stem —
raising `FileNotFoundError` when no document matches — MUST remove the
generated `# <titulo>` heading at the top of the body (so it does not become a
chapter), MUST call `detectar_secciones` and return an empty list when no point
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
