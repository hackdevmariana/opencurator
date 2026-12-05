## ADDED Requirements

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
