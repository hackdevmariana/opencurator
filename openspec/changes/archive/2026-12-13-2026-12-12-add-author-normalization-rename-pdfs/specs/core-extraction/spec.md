# Spec delta: core-extraction

## ADDED Requirements

### Requirement: author names MUST be normalized from project profiles
`core.extraction.author_normalizer` MUST expose
`normalizar_autor_desde_perfiles(autor, perfiles_dir)` returning the canonical
entity name or `None`. The function MUST only read the `*.md` files directly
inside `perfiles_dir`, in sorted order, and MUST NOT write anything. Each
profile MUST be parsed by loading the YAML block between the leading `---`
delimiters; a profile whose frontmatter is unreadable or whose `entidad` is not
a non-empty string MUST be skipped silently. An `autor` matches a profile when
its comparison key equals the key of `entidad` or of any string entry in the
optional `variantes` list; the comparison key MUST be the input converted with
NFKD decomposition, ASCII encoding, lowercase and collapsed whitespace (exact
match, no fuzzy matching). The first matching profile in sorted order MUST win
and its `entidad` MUST be returned. A missing `perfiles_dir`, an empty `autor`
or no match MUST return `None`. Non-string or empty `variantes` entries MUST be
ignored.

#### Scenario: an exact entity match returns the canonical name
- **WHEN** `_meta/perfiles/joseph-a-schumpeter.md` declares `entidad: Joseph Alois Schumpeter` and receives `autor = "joseph alois schumpeter"`
- **THEN** `Joseph Alois Schumpeter` is returned

#### Scenario: a variante matches
- **WHEN** the profile declares `variantes: [Joseph A. Schumpeter, Schumpeter]` and receives `autor = "Joseph A. Schumpeter"`
- **THEN** the profile `entidad` is returned

#### Scenario: accents and case do not affect the match
- **WHEN** a profile declares `entidad: Gabriel García Márquez` and receives `autor = "GABRIEL GARCIA MARQUEZ"`
- **THEN** the profile `entidad` is returned

#### Scenario: no match returns None
- **WHEN** no profile `entidad` or `variante` matches the given author
- **THEN** `None` is returned

#### Scenario: a missing profiles directory returns None
- **WHEN** `perfiles_dir` does not exist
- **THEN** `None` is returned and no exception is raised
