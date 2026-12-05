## ADDED Requirements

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
