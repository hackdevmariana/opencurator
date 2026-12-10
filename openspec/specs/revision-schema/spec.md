# revision-schema Specification

## Purpose
TBD - created by archiving change add-metadata-schemas. Update Purpose after archive.
## Requirements
### Requirement: RevisionMetadata MUST reject unknown fields
The model MUST be configured with `extra="forbid"`.

#### Scenario: Unknown field is rejected
- **WHEN** a RevisionMetadata is built with an undeclared field (e.g. `validado`)
- **THEN** validation fails with an "Extra inputs are not permitted" error

### Requirement: estado MUST default to "borrador" and accept only the revision states
`estado` MUST accept only the `EstadoRevision` values (`borrador`,
`pendiente_revision`, `verificado`, `rechazado`) imported from `schemas.enums`,
and MUST default to `borrador`. Obsolescence MUST NOT be a revision state.

#### Scenario: Default estado is borrador
- **WHEN** RevisionMetadata is built without `estado`
- **THEN** `estado` equals `"borrador"`

#### Scenario: Invalid revision state is rejected
- **WHEN** `estado` is set to `"obsoleto"`
- **THEN** validation fails listing `borrador`, `pendiente_revision`, `verificado` and `rechazado` as allowed values

### Requirement: hash_aprobado MUST be null or match the SHA-256 format
When present, `hash_aprobado` MUST match `^sha256:[a-f0-9]{64}$`. `None` MUST be accepted.

#### Scenario: Valid hash is accepted
- **WHEN** `hash_aprobado` is `"sha256:"` followed by 64 lowercase hex characters
- **THEN** validation succeeds

#### Scenario: Null hash is accepted
- **WHEN** `hash_aprobado` is `None`
- **THEN** validation succeeds

#### Scenario: Malformed hash is rejected
- **WHEN** `hash_aprobado` is `"sha256:xyz"`
- **THEN** validation fails with an invalid hash format error

### Requirement: governance fields MUST be optional
`revisado_por`, `fecha_revision`, `aprobado_por`, `fecha_aprobacion` and `notas` MUST be optional.
An empty RevisionMetadata MUST be valid with every optional field equal to `None`.

#### Scenario: Empty revision record is valid
- **WHEN** RevisionMetadata is built with no fields
- **THEN** validation succeeds with every optional field equal to `None`

#### Scenario: Full approval record is valid
- **WHEN** RevisionMetadata is built with estado, revisado_por, aprobado_por,
  fecha_aprobacion and hash_aprobado
- **THEN** validation succeeds and all values are preserved

### Requirement: VigenciaMetadata MUST reject unknown fields
The model MUST be configured with `extra="forbid"`.

#### Scenario: Unknown field is rejected
- **WHEN** a VigenciaMetadata is built with an undeclared field (e.g. `caducidad`)
- **THEN** validation fails with an "Extra inputs are not permitted" error

### Requirement: vigencia estado MUST default to "vigente" and accept only the validity states
`estado` MUST accept only `vigente`, `requiere_revision` or `obsoleto`, and MUST
default to `vigente`.

#### Scenario: Default estado is vigente
- **WHEN** VigenciaMetadata is built without `estado`
- **THEN** `estado` equals `"vigente"`

#### Scenario: Invalid vigencia state is rejected
- **WHEN** `estado` is set to `"verificado"`
- **THEN** validation fails listing `vigente`, `requiere_revision` and `obsoleto` as allowed values

### Requirement: revision and vigencia MUST be independent dimensions
A document's revision state and validity state MUST be settable and validatable
independently of each other.

#### Scenario: Verified but obsolete document
- **WHEN** a document has revision.estado `"verificado"` and vigencia.estado `"obsoleto"`
- **THEN** both models validate successfully without conflict

### Requirement: vigencia optional fields MUST be typed
`fecha_revision_recomendada` MUST be `None` or a valid calendar date; `motivo` MUST
be `None` or a string. The tracing fields MUST also be typed:
`fecha_verificacion` MUST be `None` or a datetime (the last verification),
`verificado_por` MUST be `None` or a non-empty string,
`fuente_verificacion` MUST be `None` or a string (URL or textual reference),
`nivel_confianza` MUST be `None` or one of `alto`, `medio`, `bajo` or
`sin_verificar`, and `caduca_en` MUST be `None` or a datetime (the explicit
expiry). All five MUST default to `None`, so documents that do not set them
keep validating and rendering unchanged.

#### Scenario: Recommended date is accepted
- **WHEN** `fecha_revision_recomendada` is `"2027-01-01"`
- **THEN** validation succeeds and the value is parsed as a date

#### Scenario: Invalid date type is rejected
- **WHEN** `fecha_revision_recomendada` is `"pronto"`
- **THEN** validation fails with a date type error

#### Scenario: tracing fields are accepted
- **WHEN** VigenciaMetadata is built with fecha_verificacion, verificado_por,
  fuente_verificacion, nivel_confianza `"alto"` and caduca_en
- **THEN** validation succeeds and all five values are preserved

#### Scenario: an invalid nivel_confianza is rejected
- **WHEN** `nivel_confianza` is `"altisimo"`
- **THEN** validation fails listing alto, medio, bajo and sin_verificar

#### Scenario: tracing fields default to None
- **WHEN** VigenciaMetadata is built without the five tracing fields
- **THEN** each of them equals `None`

### Requirement: a tracing claim on a vigente document MUST carry fecha_verificacion
`VigenciaMetadata` MUST enforce a cross-field rule with a `model_validator`:
when `estado` is `vigente` and `fecha_verificacion` is `None` while at least
one of `verificado_por`, `fuente_verificacion`, `nivel_confianza` or
`caduca_en` is present, validation MUST fail with an error naming
`fecha_verificacion`. When `estado` is `obsoleto` or `requiere_revision` the
remaining tracing fields MUST be accepted with or without
`fecha_verificacion` (the context of when it was marked is preserved).
Documents that set none of the tracing fields — including every document
written before this change, whose `vigencia` block is just
`{estado: vigente}` — MUST keep validating unchanged.

#### Scenario: a legacy document keeps validating
- **WHEN** a VigenciaMetadata carries only `estado: vigente` (no tracing fields)
- **THEN** validation succeeds with every tracing field equal to `None`

#### Scenario: vigente with tracing but no fecha is rejected
- **WHEN** `estado` is `vigente`, `fecha_verificacion` is absent and `nivel_confianza` is `"alto"`
- **THEN** a validation error names `fecha_verificacion`

#### Scenario: caduca_en alone does not justify vigente
- **WHEN** `estado` is `vigente`, `fecha_verificacion` is absent and `caduca_en` is set
- **THEN** a validation error names `fecha_verificacion`

#### Scenario: vigente with fecha is accepted
- **WHEN** `estado` is `vigente` and `fecha_verificacion` is set, with or without the other tracing fields
- **THEN** validation succeeds

#### Scenario: obsoleto keeps its tracing context without fecha
- **WHEN** `estado` is `obsoleto` with `verificado_por` and no `fecha_verificacion`
- **THEN** validation succeeds and the values are preserved

