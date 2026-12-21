# documento-schema Specification

## Purpose
TBD - created by archiving change add-root-document-schema. Update Purpose after archive.
## Requirements
### Requirement: DocumentoMetadata MUST reject unknown fields
The model MUST be configured with `extra="forbid"`.

#### Scenario: Unknown field is rejected
- **WHEN** a DocumentoMetadata is built with an undeclared field (e.g. `autor_vista`)
- **THEN** validation fails with an "Extra inputs are not permitted" error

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

### Requirement: id MUST be a valid slug
`id` MUST match `^[a-z0-9]+(-[a-z0-9]+)*$`.

#### Scenario: Valid slug is accepted
- **WHEN** `id` is `"escuela-salamanca"`
- **THEN** validation succeeds

#### Scenario: Invalid slug is rejected
- **WHEN** `id` is `"Escuela de Salamanca"`
- **THEN** validation fails with an invalid slug error

### Requirement: fecha_creacion and fecha_modificacion MUST be required datetimes
Both dates MUST be provided as ISO 8601 datetimes (timezone recommended).

#### Scenario: Missing fecha_creacion is rejected
- **WHEN** DocumentoMetadata is built without `fecha_creacion`
- **THEN** validation fails with a "Field required" error

### Requirement: fuentes MUST be a non-empty list of FuenteItem
`fuentes` MUST contain at least one `FuenteItem`, and each item MUST pass the
FuenteItem validation rules.

#### Scenario: Single valid source is accepted
- **WHEN** `fuentes` contains one valid FuenteItem
- **THEN** validation succeeds

#### Scenario: Empty fuentes is rejected
- **WHEN** `fuentes` is `[]`
- **THEN** validation fails (minimum length 1)

#### Scenario: Invalid nested source is rejected
- **WHEN** `fuentes` contains a `pdf` FuenteItem without `archivo_original`
- **THEN** validation fails with the FuenteItem type error

### Requirement: basado_en entries MUST carry documento_id and hash_cuerpo
Each `basado_en` item MUST contain `documento_id` (valid slug) and `hash_cuerpo`
(SHA-256 format). The list MUST default to empty.

#### Scenario: Valid synthesis with dependencies is accepted
- **WHEN** `basado_en` contains `{"documento_id": "escuela-salamanca", "hash_cuerpo": "sha256:<64 hex>"}`
- **THEN** validation succeeds

#### Scenario: Empty basado_en is accepted
- **WHEN** `basado_en` is omitted
- **THEN** it defaults to `[]`

#### Scenario: Invalid hash in basado_en is rejected
- **WHEN** an entry has `hash_cuerpo: "sha256:xyz"`
- **THEN** validation fails with an invalid hash format error

### Requirement: procesamiento and generacion MUST be optional
Documents created manually MUST remain valid without either block.

#### Scenario: Document without processing or generation is valid
- **WHEN** both fields are omitted
- **THEN** both equal `None`

#### Scenario: Document with processing and generation is valid
- **WHEN** both blocks are provided
- **THEN** validation succeeds and values are preserved

### Requirement: classification lists MUST default to empty and relations MUST be typed
`tags`, `conceptos` and `relaciones` MUST default to empty lists; each relation MUST
validate as a `Relacion`.

#### Scenario: Classification defaults are empty
- **WHEN** tags, conceptos and relaciones are omitted
- **THEN** all three equal `[]`

#### Scenario: Invalid nested relation is rejected
- **WHEN** `relaciones` contains an entry with `tipo: "relacionado_con"`
- **THEN** validation fails with the Relacion type error listing the canonical types

### Requirement: revision and vigencia MUST default to their governance defaults
`revision` MUST default to `RevisionMetadata()` (`estado="borrador"`) and `vigencia`
MUST default to `VigenciaMetadata()` (`estado="vigente"`).

#### Scenario: Governance defaults are applied
- **WHEN** revision and vigencia are omitted
- **THEN** `revision.estado` is `"borrador"` and `vigencia.estado` is `"vigente"`

### Requirement: hash_cuerpo MUST be null or match the SHA-256 format
When present, `hash_cuerpo` MUST match `^sha256:[a-f0-9]{64}$`.

#### Scenario: Valid hash_cuerpo is accepted
- **WHEN** `hash_cuerpo` is `"sha256:"` followed by 64 lowercase hex characters
- **THEN** validation succeeds

#### Scenario: Malformed hash_cuerpo is rejected
- **WHEN** `hash_cuerpo` is `"abc123"`
- **THEN** validation fails with an invalid hash format error

### Requirement: verified documents MUST be fully approved
When `revision.estado` is `"verificado"`, the document MUST provide `hash_cuerpo`,
`revision.hash_aprobado` and `revision.aprobado_por`.

#### Scenario: Verified document without hash_cuerpo is rejected
- **WHEN** revision.estado is `"verificado"` and `hash_cuerpo` is `None`
- **THEN** validation fails requiring `hash_cuerpo`

#### Scenario: Verified document without hash_aprobado is rejected
- **WHEN** revision.estado is `"verificado"` with `hash_cuerpo` but without `revision.hash_aprobado`
- **THEN** validation fails requiring `revision.hash_aprobado`

#### Scenario: Verified document without aprobado_por is rejected
- **WHEN** revision.estado is `"verificado"` with hash_cuerpo and hash_aprobado but without `revision.aprobado_por`
- **THEN** validation fails requiring `revision.aprobado_por`

#### Scenario: Fully verified document is accepted
- **WHEN** revision.estado is `"verificado"` with hash_cuerpo, hash_aprobado and aprobado_por
- **THEN** validation succeeds

### Requirement: helper methods MUST produce slugs, hashes and Markdown
`generar_id` MUST produce a slug, `calcular_hash` MUST produce a SHA-256 string,
and `to_frontmatter`/`to_markdown` MUST round-trip through YAML.

#### Scenario: generar_id produces a valid slug
- **WHEN** `generar_id("La Escuela de Salamanca")` is called
- **THEN** the result matches the slug pattern

#### Scenario: calcular_hash produces SHA-256 format
- **WHEN** `calcular_hash("contenido")` is called
- **THEN** the result matches `^sha256:[a-f0-9]{64}$`

#### Scenario: Markdown round-trips through frontmatter
- **WHEN** `to_markdown(cuerpo)` output is parsed back into DocumentoMetadata
- **THEN** identity, governance and hash values are preserved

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

### Requirement: DocumentoMetadata MUST round-trip from Markdown frontmatter
`desde_markdown(texto)` MUST extract the YAML frontmatter between the leading
`---` markers and validate it into a `DocumentoMetadata`; missing frontmatter or
invalid YAML MUST raise `ValueError`.

#### Scenario: valid Markdown round-trips through frontmatter
- **WHEN** a document's `to_markdown(cuerpo)` output is read back with
  `desde_markdown`
- **THEN** identity, governance and hash values are preserved

#### Scenario: missing frontmatter is rejected
- **WHEN** `desde_markdown` receives text without `---` frontmatter
- **THEN** `ValueError` is raised

#### Scenario: invalid YAML is rejected
- **WHEN** the frontmatter block is not valid YAML
- **THEN** `ValueError` is raised

### Requirement: DocumentoMetadata MUST expose an optional autor field
`autor` MUST be an optional list of strings defaulting to `None`, holding the
authors extracted for the document. It MUST be omitted from the YAML frontmatter
when it is `None` and MUST round-trip unchanged when it is present.

#### Scenario: autor defaults to None
- **WHEN** DocumentoMetadata is built without `autor`
- **THEN** `autor` equals `None` and the frontmatter does not contain an `autor`
  key

#### Scenario: Proposed authors are preserved through the frontmatter
- **WHEN** `autor` is provided as `["Friedrich A. Hayek"]`
- **THEN** `to_markdown`/`desde_markdown` preserves the same list

#### Scenario: Non-list autor is rejected
- **WHEN** `autor` is provided as a string
- **THEN** validation fails with a `ValidationError`

### Requirement: DocumentoMetadata MUST expose a notas list of Nota records
`DocumentoMetadata` MUST expose a `notas` field that defaults to an empty
list. Each entry MUST validate as a `Nota` record with exactly two fields:
`fecha`, an ISO-8601 UTC timestamp string, and `contenido`, a non-empty
string. `Nota` MUST be configured with `extra="forbid"`. The field MUST be
emitted by `to_frontmatter`/`to_markdown` and MUST round-trip unchanged
through `desde_markdown`.

#### Scenario: notas defaults to an empty list
- **WHEN** DocumentoMetadata is built without `notas`
- **THEN** `notas` equals `[]`

#### Scenario: A note round-trips through the frontmatter
- **WHEN** `notas` is provided as `[{"fecha": "2026-12-08T10:00:00+00:00", "contenido": "revisar página 12"}]` and the document is written with `to_markdown` and read back with `desde_markdown`
- **THEN** the same single note with the same `fecha` and `contenido` is preserved

#### Scenario: Empty note content is rejected
- **WHEN** a `Nota` is built with `contenido: ""`
- **THEN** validation fails with a minimum-length error

#### Scenario: Unknown note fields are rejected
- **WHEN** a `Nota` is built with an undeclared field (e.g. `autor`)
- **THEN** validation fails with an "Extra inputs are not permitted" error

### Requirement: DocumentoMetadata MUST expose optional chapter provenance fields
`DocumentoMetadata` MUST declare two optional fields next to the classification
block: `libro_original: Optional[str]`, holding the slug of the document the
chapter was split from, and `numero_capitulo: Optional[int]`, holding the
1-based chapter number (MUST be rejected when present and less than 1).
Both MUST default to `None`, MUST be accepted by validation for ordinary
(non-chapter) documents and MUST survive a Markdown round-trip
(`to_markdown` → `desde_markdown`). The `extra="forbid"` behaviour MUST be
preserved for any other undeclared field.

#### Scenario: ordinary documents are unaffected
- **WHEN** a `DocumentoMetadata` is built without `libro_original` or `numero_capitulo`
- **THEN** both fields equal `None` and validation succeeds

#### Scenario: chapter metadata round-trips through Markdown
- **WHEN** a document declares `libro_original: la-accion-humana` and `numero_capitulo: 3` and is written with `to_markdown` then parsed with `desde_markdown`
- **THEN** both fields are restored with the same values

#### Scenario: a chapter number below one is rejected
- **WHEN** `numero_capitulo` is `0`
- **THEN** validation fails with a numeric-range error

#### Scenario: unknown fields are still rejected
- **WHEN** `DocumentoMetadata` is built with an undeclared field such as `capitulo_padre`
- **THEN** validation fails with an "Extra inputs are not permitted" error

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

### Requirement: DocumentoMetadata MUST expose an entidades list
`DocumentoMetadata` MUST expose an `entidades: List[str]` field in the
Classification section with `Field(default_factory=list)`, so documents whose
frontmatter carries an `entidades:` list (written by `oc discover --apply`)
MUST validate and round-trip through `desde_markdown`/`to_frontmatter`
preserving the list, documents without the field MUST keep validating with
the empty default, `extra="forbid"` MUST keep rejecting any other unknown
field, and non-string entries MUST be rejected.

#### Scenario: a document with entidades round-trips
- **WHEN** `desde_markdown` parses a frontmatter containing
  `entidades: [Ada Lovelace, Alan Turing]` and the result is dumped again
- **THEN** the `entidades` list survives with the same two values

#### Scenario: documents without entidades still validate
- **WHEN** `desde_markdown` parses a legacy frontmatter without `entidades`
- **THEN** validation succeeds and `entidades` defaults to `[]`

#### Scenario: unknown fields remain rejected
- **WHEN** a frontmatter carries `entidadess:` (typo) or a non-string entry
- **THEN** validation fails

