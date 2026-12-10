## MODIFIED Requirements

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

## ADDED Requirements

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
