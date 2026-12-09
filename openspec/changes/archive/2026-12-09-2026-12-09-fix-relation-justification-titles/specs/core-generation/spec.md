## MODIFIED Requirements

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
