# Spec delta: documento-schema

## ADDED Requirements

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
