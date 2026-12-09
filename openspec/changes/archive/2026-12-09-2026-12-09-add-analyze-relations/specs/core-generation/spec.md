## ADDED Requirements

### Requirement: relation analysis MUST propose typed links between documents
The `core.generation.relations` module MUST expose `RelacionPropuesta`, a frozen
dataclass with fields `origen: str`, `destino: str`, `tipo: str`,
`justificacion: str` and `confianza: float`, and the pure function
`analizar_relaciones(base: Path, llm: LLMProvider, min_confianza: float = 0.7)
-> list[RelacionPropuesta]` with no Rich/Typer dependency. It MUST raise
`FileNotFoundError` (the `oc init` message) when neither `00_inbox/` nor
`10_docs/` exists, and MUST raise `ValueError` when `min_confianza` is outside
`[0.0, 1.0]` — in both cases before calling the LLM. It MUST walk the documents
returned by `listar_documentos` (ordered by id); for each document the summary
sent to the LLM MUST be the frontmatter `resumen` field, or the first 500 words
of the Markdown body when `resumen` is absent or empty; a project with zero
documents MUST return `[]` without calling the LLM. It MUST make exactly one
`llm.generar` call whose Spanish prompt lists every document id with its summary
and asks for a JSON array of objects with the fields `origen`, `destino`, `tipo`
(one of the seven canonical types), `justificacion` (1-2 frases) and `confianza`
(0.0 a 1.0). The answer MUST be recovered the way quote extraction recovers JSON
(code fences, surrounding prose, a wrapper object, or a single object wrapped
into a one-element array) and MUST raise `ValueError` when nothing can be
recovered, so a parse error never looks like "no proposals found". Each element MUST become a `RelacionPropuesta`; elements missing required
fields or with a non-numeric `confianza` MUST be discarded. The function MUST
discard proposals whose `confianza` is below `min_confianza` or outside
`[0.0, 1.0]`, whose `tipo` is outside the canonical set, whose `origen` or
`destino` is not a document id of the project, where `origen` equals `destino`,
where an identical relation (same `destino` id and `tipo`) already exists on the
origin document (via `leer_relaciones`), and where the same (origen, destino,
tipo) triple was already proposed earlier in the same answer (first occurrence
wins). It MUST return the surviving proposals ordered by (`origen`, `destino`,
`tipo`) and MUST NOT modify any file.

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
