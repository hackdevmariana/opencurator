# relacion-schema Specification

## Purpose
TBD - created by archiving change add-metadata-schemas. Update Purpose after archive.
## Requirements
### Requirement: RelacionMetadata MUST reject unknown fields
The model MUST be configured with `extra="forbid"` so any undeclared field causes a
validation error.

#### Scenario: Unknown field is rejected
- **WHEN** a Relacion is built with an undeclared field (e.g. `peso`)
- **THEN** validation fails with an "Extra inputs are not permitted" error

### Requirement: destino and tipo MUST be required and justificacion optional
The destination document ID (`destino`) MUST be provided and MUST NOT be empty or
whitespace-only. `nota` and `justificacion` MUST be optional and default to `None`.

#### Scenario: Minimal valid relationship
- **WHEN** Relacion is built with only `destino` and `tipo`
- **THEN** validation succeeds and `nota` is `None`

#### Scenario: Missing destino is rejected
- **WHEN** Relacion is built without `destino`
- **THEN** validation fails with a "Field required" error

#### Scenario: Empty destino is rejected
- **WHEN** Relacion is built with `destino=""`
- **THEN** validation fails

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

### Requirement: tipo MUST be one of the canonical relation types
`tipo` MUST accept only `refuta`, `apoya`, `amplia`, `cita`, `contrasta`, `influye`
or `depende_de` (the `TIPOS_RELACION` set).

#### Scenario: Valid tipo is accepted
- **WHEN** Relacion is built with `tipo="apoya"`
- **THEN** validation succeeds

#### Scenario: Invalid tipo is rejected
- **WHEN** Relacion is built with `tipo="relacionado_con"`
- **THEN** validation fails listing the seven canonical types

### Requirement: estado MUST be optional and accept only propuesto, verificado or descartado
`estado` MUST accept only `propuesto`, `verificado` or `descartado`, MUST be
optional and MUST default to `None`.

#### Scenario: Default estado is None
- **WHEN** Relacion is built without `estado`
- **THEN** `estado` is `None`

#### Scenario: Valid estado is accepted
- **WHEN** `estado` is set to `"verificado"`
- **THEN** validation succeeds

#### Scenario: Invalid estado is rejected
- **WHEN** `estado` is set to `"pendiente"`
- **THEN** validation fails listing `propuesto`, `verificado` and `descartado`

### Requirement: origen MUST be optional and accept only manual, ia or importado
`origen` MUST accept only `manual`, `ia` or `importado`, MUST be optional and MUST
default to `None`.

#### Scenario: Default origen is None
- **WHEN** Relacion is built without `origen`
- **THEN** `origen` is `None`

#### Scenario: Invalid origen is rejected
- **WHEN** `origen` is set to `"robot"`
- **THEN** validation fails listing `manual`, `ia` and `importado`

