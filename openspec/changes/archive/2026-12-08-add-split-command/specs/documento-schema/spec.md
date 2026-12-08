## ADDED Requirements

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
