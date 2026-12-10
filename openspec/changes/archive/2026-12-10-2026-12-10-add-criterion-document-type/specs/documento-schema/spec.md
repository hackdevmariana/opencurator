## MODIFIED Requirements

### Requirement: identity fields MUST be required and version_esquema MUST default to "1.0"
`id`, `titulo` and `tipo` MUST be provided. `version_esquema` MUST default to
`"1.0"`. `tipo` MUST be one of the `TipoDocumento` values: `fuente`,
`sintesis`, `glosario`, `faq`, `indice`, `procedimiento`, `argumento`,
`mapa_conceptual`, `perfil` or `criterio`.

#### Scenario: Default version_esquema
- **WHEN** DocumentoMetadata is built without `version_esquema`
- **THEN** `version_esquema` equals `"1.0"`

#### Scenario: Missing titulo is rejected
- **WHEN** DocumentoMetadata is built without `titulo`
- **THEN** validation fails with a "Field required" error

#### Scenario: the criterion type is accepted
- **WHEN** `tipo` is `"criterio"` together with a valid `nivel`
- **THEN** validation succeeds

#### Scenario: an unknown type is rejected
- **WHEN** `tipo` is `"guia"`
- **THEN** validation fails against the allowed values

## ADDED Requirements

### Requirement: criterion documents MUST declare their normative level and other types MUST NOT carry criterion fields
`DocumentoMetadata` MUST expose the optional fields
`nivel: Optional[Literal["preferencia", "obligacion", "restriccion",
"excepcion"]]`, `ambito: Optional[str]` and
`fecha_decision: Optional[datetime]`, all defaulting to `None`. A
`model_validator` MUST enforce: when `tipo` is `criterio`, `nivel` is REQUIRED
and the error MUST name `nivel` and the four allowed values; when `tipo` is
anything else, `nivel`, `ambito` and `fecha_decision` MUST each be absent or
`None` and the error MUST list which of the three fields were set. `ambito` MUST
NOT be empty or whitespace-only when provided. Documents that do not set these
fields MUST keep validating and MUST render byte-identical frontmatter
(`exclude_none`).

#### Scenario: a criterion with a level is accepted
- **WHEN** a document with `tipo: criterio` and `nivel: preferencia` is built without `ambito` or `fecha_decision`
- **THEN** validation succeeds

#### Scenario: a criterion without nivel is rejected
- **WHEN** `tipo` is `criterio` and `nivel` is absent
- **THEN** a validation error names `nivel` and the four allowed values

#### Scenario: criterion fields on another type are rejected
- **WHEN** `tipo` is `fuente` and `nivel: "obligacion"` is set
- **THEN** a validation error lists `nivel` as offending (and `ambito`/`fecha_decision` when also set)

#### Scenario: an invalid nivel is rejected
- **WHEN** `nivel` is `"vital"` on a criterion
- **THEN** validation fails against the Literal values

#### Scenario: an empty ambito is rejected
- **WHEN** `ambito` is `"   "` on a criterion
- **THEN** validation fails with a non-empty error

#### Scenario: documents without the new fields stay valid
- **WHEN** an existing payload without `nivel`, `ambito` or `fecha_decision` is validated and re-rendered
- **THEN** validation succeeds and `to_frontmatter()` output is unchanged
