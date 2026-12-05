## MODIFIED Requirements

### Requirement: extraer_metadatos MUST prompt the injected LLM and parse semantic JSON
`extraer_metadatos(texto_crudo, tipo_fuente, llm)` MUST validate `tipo_fuente`
against `TipoFuenteItem` before calling the LLM, build a prompt containing both
inputs, and parse the response as JSON yielding exactly the semantic keys
`titulo`, `tags`, `resumen`, `conceptos` with their expected types, plus an
optional `autor` list. The prompt MUST request the author explicitly. A missing
`autor` MUST yield `None`; a string `autor` MUST be coerced to a single-element
list; `tags` and `conceptos` MUST be normalised to slugs.

#### Scenario: Fake LLM returning valid JSON produces a typed dict
- **WHEN** the injected LLM returns valid JSON with the semantic keys
- **THEN** a dict with `titulo` (str), `tags` (list), `resumen` (str),
  `conceptos` (list) and `autor` (list or None) is returned

#### Scenario: Missing autor yields None
- **WHEN** the LLM response omits `autor`
- **THEN** the returned dict has `autor` equal to `None`

#### Scenario: String autor is coerced to a list
- **WHEN** the LLM response has `"autor": "Friedrich A. Hayek"`
- **THEN** the returned dict has `autor` equal to `["Friedrich A. Hayek"]`

#### Scenario: The prompt contains tipo_fuente and texto_crudo
- **WHEN** `extraer_metadatos` is called
- **THEN** the recorded prompt includes both the `tipo_fuente` value, the raw text
  and a request for the `autor` key

### Requirement: ensamblar_documento MUST compute the fields the LLM must not decide
`ensamblar_documento` MUST derive `id` with `generar_id(titulo)` and
`hash_cuerpo` with `calcular_hash(cuerpo)`; it MUST accept
`(cuerpo, metadatos_propuestos, fuente_original, tipo_documento="fuente",
procesamiento=None, generacion=None)`, validate the optional `procesamiento` and
`generacion` dicts as their schema models, use UTC now for both dates, keep
governance defaults (`borrador` / `vigente`), and pass `resumen` and `autor`
through. When `autor` is proposed and the original source has no author, it MUST
be mirrored into `fuentes[0].autor` without mutating the caller's dict or
overwriting an existing source author.

#### Scenario: id is derived from the proposed titulo
- **WHEN** `metadatos_propuestos["titulo"]` is `"La Escuela de Salamanca"`
- **THEN** `id` equals `generar_id` of that titulo

#### Scenario: hash_cuerpo equals calcular_hash of the body
- **WHEN** `ensamblar_documento` receives a `cuerpo`
- **THEN** `hash_cuerpo` equals `DocumentoMetadata.calcular_hash(cuerpo)`

#### Scenario: Governance starts as borrador and vigente
- **WHEN** a document is assembled
- **THEN** `revision.estado` is `"borrador"` and `vigencia.estado` is `"vigente"`

#### Scenario: Dates are timezone-aware UTC datetimes
- **WHEN** a document is assembled
- **THEN** both dates are aware datetimes close to the current UTC time

#### Scenario: LLM-proposed computed fields are ignored
- **WHEN** `metadatos_propuestos` also contains `id` or `hash_cuerpo` values
- **THEN** those values are ignored and the code-computed ones are used

#### Scenario: Missing titulo raises
- **WHEN** `metadatos_propuestos` has no `titulo`
- **THEN** validation fails with a "Field required" error

#### Scenario: procesamiento and generacion dicts are validated and preserved
- **WHEN** valid `procesamiento` and `generacion` dicts are passed
- **THEN** the assembled document preserves them as typed models

#### Scenario: invalid procesamiento dict is rejected
- **WHEN** `procesamiento` lacks `herramienta` or has an invalid tool name
- **THEN** `ValidationError` is raised

#### Scenario: Proposed autor reaches the document and its source
- **WHEN** `metadatos_propuestos` includes `autor` and the original source has no
  author
- **THEN** the assembled document and `fuentes[0]` both carry that author list

#### Scenario: Existing source author is not overwritten
- **WHEN** the original source already has an `autor` list and metadata proposes a
  different one
- **THEN** `fuentes[0].autor` keeps the original list
