# Spec delta: core-generation

## ADDED Requirements

### Requirement: the core MUST count profile mentions and update references
`core.generation.enrichment` MUST expose
`contar_referencias(entidad, variantes, documentos)` and
`aplicar_referencias(texto, referencias, base)`, two functions that never write
files, never rename or delete anything and never call an LLM.
`contar_referencias` MUST combine the entity and every declared variant into a
**single word-boundary pattern** built with the shared author-name
normalization, so a span covered by two names is counted once; it MUST count
occurrences in the document frontmatter fields and body, case- and
accent-insensitively, and `Mises` MUST NOT match inside `promises`. It MUST
return one frozen `ReferenciaContada` per document with at least one mention,
carrying `ruta`, `titulo` and `conteo`, sorted by count descending, then title
ascending, then path. `aplicar_referencias` MUST return the profile text with
only the `## Referencias` section rebuilt: existing references are matched by
their relative link path, an existing reference MUST have its counter refreshed
instead of being duplicated, a reference whose document has no current mentions
MUST be kept with its previous counter, lines that do not parse as references
MUST be preserved verbatim after the sorted ones, new lines MUST use the same
format as profile rendering (`- [Título](ruta_relativa) · N menciones`, title
truncated at 60 characters) and the whole section MUST be ordered by count
descending. The frontmatter and the rest of the body MUST be preserved byte for
byte; when the profile has no `## Referencias` section it MUST be appended at
the end.

#### Scenario: mentions are counted through variants
- **WHEN** `contar_referencias` receives entity `Ludwig von Mises`, variant
  `Mises` and a document whose body only says `Mises`
- **THEN** that document is returned with its mention count

#### Scenario: word boundaries are respected
- **WHEN** a document only contains the word `promises` and the entity is `Mises`
- **THEN** the document is not returned

#### Scenario: a span covered by two names is counted once
- **WHEN** the entity is `Ludwig von Mises`, the variant is `Mises` and the body
  contains `Ludwig von Mises` once and a standalone `Mises` once
- **THEN** the document count is `2`, not `3`

#### Scenario: an existing counter is refreshed without duplication
- **WHEN** the profile already contains `- [Doc](../../10_docs/doc.md) · 9 menciones`
  and the new count for that path is `2`
- **THEN** the rebuilt section has one line for that path with `· 2 menciones`

#### Scenario: a reference without current mentions is preserved
- **WHEN** a document has a reference line in the profile but no mentions in the
  corpus
- **THEN** the line is kept with its previous counter

#### Scenario: unparseable lines are preserved
- **WHEN** the section contains a line that is not a reference link
- **THEN** the line is kept verbatim after the sorted references

#### Scenario: the section is ordered by count descending
- **WHEN** two documents have 5 and 2 mentions
- **THEN** the 5-mention reference precedes the 2-mention one

#### Scenario: frontmatter and body are preserved byte for byte
- **WHEN** `aplicar_referencias` rebuilds a profile
- **THEN** the frontmatter and every section other than `## Referencias` are
  identical to the input, and no file is written
