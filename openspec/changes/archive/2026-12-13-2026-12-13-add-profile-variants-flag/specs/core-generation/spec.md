# Spec delta: core-generation

## ADDED Requirements

### Requirement: the profile variantes helpers MUST be pure functions
`core.generation.profile` MUST expose `generar_variantes_automaticas(nombre:
str) -> list[str]` returning the common mutations of a person name: the full
canonical name, the name with the initial of the second given name (when there
are at least two tokens), the name without the second given name (only when
more than one token remains), the surname alone, the lowercase and uppercase
forms of the canonical name, the lowercase form of the initial variant, and the
name without `PARTICULAS` particles. Entries MUST be stripped, empty results
dropped, exact duplicates removed keeping the first occurrence, and the result
MUST be sorted alphabetically with a case-insensitive key (stable). It MUST
also expose `mergear_variantes(existentes, nuevas) -> list[str]` which strips
entries, drops empty ones, removes case-insensitive duplicates among
`existentes` keeping the first occurrence, and drops any entry of `nuevas`
whose case-insensitive form is already present in the result, keeping exact
duplicates within `nuevas` out (first occurrence wins); existing variants win
and order is preserved (existing first, then new), so case-distinct forms
generated automatically survive when they do not collide with a declared
variant. Both
functions MUST be pure: no filesystem access, no LLM calls, no clock.
`renderizar_markdown` MUST merge the variants received from the flags with the
ones already declared in the destination profile, and MUST keep the existing
list unchanged when no new variants are given.

#### Scenario: automatic variants cover common mutations
- **WHEN** `generar_variantes_automaticas("Joseph Alois Schumpeter")` is called
- **THEN** the result includes `Joseph Alois Schumpeter`, `Joseph A. Schumpeter`,
  `Joseph Schumpeter`, `Schumpeter`, `joseph alois schumpeter`,
  `JOSEPH ALOIS SCHUMPETER` and `joseph a. schumpeter`, with no exact
  duplicates and sorted case-insensitively

#### Scenario: automatic variants drop particles
- **WHEN** `generar_variantes_automaticas("Ludwig von Mises")` is called
- **THEN** the result includes `Ludwig Mises`

#### Scenario: a single-token name degrades gracefully
- **WHEN** `generar_variantes_automaticas("Platón")` is called
- **THEN** the result contains the canonical form and its case variants without
  raising an error and without duplicates

#### Scenario: merge keeps existing case and appends new variants
- **WHEN** `mergear_variantes(["Schumpeter"], ["schumpeter", "Prof. Schumpeter"])` is called
- **THEN** the result is `["Schumpeter", "Prof. Schumpeter"]`

#### Scenario: merge strips entries and preserves order
- **WHEN** `mergear_variantes([], [" b ", "", "a"])` is called
- **THEN** the result is `["b", "a"]`

#### Scenario: renderer merges flag variants with declared ones
- **WHEN** the destination profile declares `variantes: [Schumpeter]` and the
  renderer receives `Prof. Schumpeter` as new variants
- **THEN** the new frontmatter declares `Schumpeter` and `Prof. Schumpeter`

#### Scenario: renderer without new variants only preserves
- **WHEN** the renderer receives no new variants and the destination profile
  declares `variantes`
- **THEN** the new frontmatter keeps exactly the same list
