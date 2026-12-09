## MODIFIED Requirements

### Requirement: classification lists MUST default to empty and relations MUST be typed
`tags`, `conceptos` and `relaciones` MUST default to empty lists; each relation MUST
validate as a `Relacion`.

#### Scenario: Classification defaults are empty
- **WHEN** tags, conceptos and relaciones are omitted
- **THEN** all three equal `[]`

#### Scenario: Invalid nested relation is rejected
- **WHEN** `relaciones` contains an entry with `tipo: "relacionado_con"`
- **THEN** validation fails with the Relacion type error listing the canonical types
