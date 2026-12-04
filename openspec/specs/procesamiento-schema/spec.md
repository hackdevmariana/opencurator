# procesamiento-schema Specification

## Purpose
TBD - created by archiving change add-metadata-schemas. Update Purpose after archive.
## Requirements
### Requirement: ProcesamientoMetadata MUST reject unknown fields
The model MUST be configured with `extra="forbid"`.

#### Scenario: Unknown field is rejected
- **WHEN** a ProcesamientoMetadata is built with an undeclared field (e.g. `motor`)
- **THEN** validation fails with an "Extra inputs are not permitted" error

### Requirement: herramienta MUST be required and limited to the conversion tools
`herramienta` MUST be provided and MUST accept only the `HerramientaConversion`
values imported from `schemas.enums` (`markitdown`, `marker`, `trafilatura`,
`whisper`, `manual`).

#### Scenario: Valid tool is accepted
- **WHEN** `herramienta` is `"marker"` and `fecha_conversion` is provided
- **THEN** validation succeeds

#### Scenario: Missing herramienta is rejected
- **WHEN** ProcesamientoMetadata is built without `herramienta`
- **THEN** validation fails with a "Field required" error

#### Scenario: Unknown tool is rejected
- **WHEN** `herramienta` is `"pdfium"`
- **THEN** validation fails listing the five allowed values

### Requirement: fecha_conversion MUST be required
`fecha_conversion` MUST be provided as a datetime (ISO 8601, timezone recommended).

#### Scenario: Missing fecha_conversion is rejected
- **WHEN** ProcesamientoMetadata is built without `fecha_conversion`
- **THEN** validation fails with a "Field required" error

### Requirement: optional processing fields MUST default to None
`version_herramienta` and `palabras_estimadas` MUST be optional.

#### Scenario: Minimal processing record is valid
- **WHEN** ProcesamientoMetadata is built with only `herramienta` and `fecha_conversion`
- **THEN** validation succeeds and the optional fields equal `None`

### Requirement: GeneracionMetadata MUST reject unknown fields
The model MUST be configured with `extra="forbid"`.

#### Scenario: Unknown field is rejected
- **WHEN** a GeneracionMetadata is built with an undeclared field (e.g. `clave_api`)
- **THEN** validation fails with an "Extra inputs are not permitted" error

### Requirement: GeneracionMetadata MUST allow partial traceability
Every field MUST be optional: `proveedor`, `modelo`, `fecha`, `prompt_id`, `prompt_version`,
`parametros`, `tokens_entrada`, `tokens_salida` and `coste_estimado_eur`.
Documents generated without an LLM MUST remain valid.

#### Scenario: Empty generation record is valid
- **WHEN** GeneracionMetadata is built with no fields
- **THEN** validation succeeds with every field equal to `None`

#### Scenario: Full generation record is valid
- **WHEN** GeneracionMetadata is built with proveedor, modelo, fecha, prompt_id,
  prompt_version, parametros, tokens and coste
- **THEN** validation succeeds and all values are preserved

### Requirement: parametros MUST accept arbitrary JSON-compatible values
`parametros` MUST accept any mapping (e.g. model parameters such as temperature).

#### Scenario: Model parameters are accepted
- **WHEN** `parametros` is `{"temperature": 0.2}`
- **THEN** validation succeeds and the mapping is preserved unchanged

