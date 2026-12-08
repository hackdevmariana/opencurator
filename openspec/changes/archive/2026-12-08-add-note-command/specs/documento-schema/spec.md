## ADDED Requirements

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
