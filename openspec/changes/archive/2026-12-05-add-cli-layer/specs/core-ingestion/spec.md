## MODIFIED Requirements

### Requirement: ensamblar_documento MUST compute the fields the LLM must not decide
`ensamblar_documento` MUST derive `id` with `generar_id(titulo)` and
`hash_cuerpo` with `calcular_hash(cuerpo)`; it MUST accept
`(cuerpo, metadatos_propuestos, fuente_original, tipo_documento="fuente",
procesamiento=None, generacion=None)`, validate the optional `procesamiento` and
`generacion` dicts as their schema models, use UTC now for both dates, keep
governance defaults (`borrador` / `vigente`) and pass `resumen` through.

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
