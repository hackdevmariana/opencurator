## ADDED Requirements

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
