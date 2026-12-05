## ADDED Requirements

### Requirement: DocumentoMetadata MUST expose an optional resumen field
`resumen` MUST be an optional string defaulting to `None`, holding the semantic
summary proposed by metadata extraction.

#### Scenario: resumen defaults to None
- **WHEN** DocumentoMetadata is built without `resumen`
- **THEN** `resumen` equals `None`

#### Scenario: Proposed resumen is preserved
- **WHEN** `resumen` is provided as a non-empty string
- **THEN** validation succeeds and the value is preserved

#### Scenario: Non-string resumen is rejected
- **WHEN** `resumen` is provided as a list
- **THEN** validation fails
