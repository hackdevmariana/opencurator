## MODIFIED Requirements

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

## ADDED Requirements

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
