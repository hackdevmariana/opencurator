# relacion-schema Specification

## Purpose
TBD - created by archiving change add-metadata-schemas. Update Purpose after archive.
## Requirements
### Requirement: RelacionMetadata MUST reject unknown fields
The model MUST be configured with `extra="forbid"` so any undeclared field causes a
validation error.

#### Scenario: Unknown field is rejected
- **WHEN** a RelacionMetadata is built with an undeclared field (e.g. `peso`)
- **THEN** validation fails with an "Extra inputs are not permitted" error

### Requirement: destino and tipo MUST be required and justificacion optional
The destination document ID (`destino`) and the relationship type (`tipo`) MUST be
provided. The justification MUST be optional and default to `None`.

#### Scenario: Minimal valid relationship
- **WHEN** RelacionMetadata is built with only `destino` and `tipo`
- **THEN** validation succeeds and `justificacion` is `None`

#### Scenario: Missing destino is rejected
- **WHEN** RelacionMetadata is built without `destino`
- **THEN** validation fails with a "Field required" error

### Requirement: estado MUST default to "sugerida" and accept only the relationship states
`estado` MUST accept only `sugerida`, `confirmada` or `rechazada`, and MUST default to
`sugerida`.

#### Scenario: Default estado is sugerida
- **WHEN** RelacionMetadata is built without `estado`
- **THEN** `estado` equals `"sugerida"`

#### Scenario: Valid estado is accepted
- **WHEN** `estado` is set to `"confirmada"`
- **THEN** validation succeeds

#### Scenario: Invalid estado is rejected
- **WHEN** `estado` is set to `"pendiente"`
- **THEN** validation fails listing `sugerida`, `confirmada` and `rechazada` as allowed values

### Requirement: origen MUST default to "ia" and accept only humano, ia or sistema
`origen` MUST accept only `humano`, `ia` or `sistema`, and MUST default to `ia`.

#### Scenario: Default origen is ia
- **WHEN** RelacionMetadata is built without `origen`
- **THEN** `origen` equals `"ia"`

#### Scenario: Invalid origen is rejected
- **WHEN** `origen` is set to `"robot"`
- **THEN** validation fails listing `humano`, `ia` and `sistema` as allowed values

