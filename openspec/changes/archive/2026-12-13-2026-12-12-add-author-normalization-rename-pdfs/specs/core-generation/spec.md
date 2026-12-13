# Spec delta: core-generation

## MODIFIED Requirements

### Requirement: the profile Markdown MUST use the agreed format
`_meta/perfiles/<slug>.md` MUST start with a YAML frontmatter block delimited by
`---` containing `entidad`, `generado` (ISO-8601 UTC) and an `obras` list where
each work has a `titulo` and an `origen` of either `ia` or `metadatos`, followed
by `# Perfil: <entidad>`, a `Generado automáticamente el <ISO-8601 UTC>` line
and the sections `## Resumen`, `## Ideas clave / Contribuciones`,
`## Obras mencionadas` and `## Referencias` in that order, where each reference
link resolves relative to `_meta/perfiles/` (e.g. `../../00_inbox/<file>.md`),
uses the document title as link text and shows the mention count. When no works
are available the `obras` list MUST be empty. The frontmatter MAY include an
optional `variantes` list of alternative author spellings used to normalize
author names; profiles without `variantes` MUST remain conformant. When a
profile is regenerated over an existing file, a previously declared `variantes`
list MUST be preserved in the new frontmatter.

#### Scenario: relative links resolve from _meta/perfiles
- **WHEN** the entity appears in documents of both `00_inbox/` and `10_docs/`
- **THEN** every reference resolves relative to `_meta/perfiles/` and includes
  the mention count

#### Scenario: works declare their origin in YAML
- **WHEN** at least one work is available
- **THEN** the frontmatter lists each work with `titulo` and `origen` equal to
  `ia` for LLM works and `metadatos` for metadata works, and the Markdown body
  starts with `# Perfil:` right after the frontmatter

#### Scenario: profiles without variantes are conformant
- **WHEN** a profile whose frontmatter has no `variantes` key is parsed
- **THEN** it is accepted as a valid profile

#### Scenario: variantes is declared in the frontmatter
- **WHEN** a profile declares `variantes` with alternative spellings
- **THEN** the frontmatter keeps that list and the rest of the format is
  unchanged

#### Scenario: regeneration preserves variantes
- **WHEN** `oc generate profile` regenerates a profile whose existing file
  declares `variantes`
- **THEN** the new frontmatter still contains the same `variantes` list
