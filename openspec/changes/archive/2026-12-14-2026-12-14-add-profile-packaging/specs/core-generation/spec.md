# Spec delta: core-generation

## ADDED Requirements

### Requirement: the core MUST package and unpackage profiles
`core/generation/packaging.py` MUST be the single implementation of profile packaging, exposing `empaquetar_perfiles(rutas, output, strip_refs)` and `desempaquetar_perfiles(archivo, destino)`; the CLI MUST NOT embed tar or merge logic. `empaquetar_perfiles` MUST write a `.tar.gz` whose root holds a `manifest.json` (with `formato: "opencurator-perfiles"`, `version`, an ISO-8601 UTC `fecha_creacion` and a `perfiles` list of `{archivo, entidad}`)
plus one `<slug>.md` per selected profile; when `strip_refs` is true it MUST
replace only the body of the `## Referencias` section with
`_(Las referencias se generarán al ejecutar oc enrich-profiles en esta wiki)_`
keeping the heading and every other byte, otherwise profiles MUST be added
byte-identical, and the source files MUST NOT be modified. It MUST create
missing parent directories of `output` and return a frozen result dataclass.
`desempaquetar_perfiles` MUST validate everything before writing anything: the
manifest must be present, well-formed JSON declaring exactly the `.md`
entries, and every entry must be a relative `.md` path with no `..`, no
absolute path, no symlink and no duplicate — otherwise it MUST raise
`ValueError`. It MUST write new profiles to `destino` as-is; for existing
destinations it MUST write the merged content — `variantes` via
`mergear_variantes(existing, incoming)` with existing entries winning, `obras`
unioned by `slugificar(titulo)` with the existing entry winning — while the
existing body, references included, MUST be preserved byte for byte, and
content that would be byte-identical MUST NOT be rewritten. Both functions MUST
raise `ValueError` on invalid input instead of returning an empty result.

#### Scenario: the package holds profiles and a manifest
- **WHEN** `empaquetar_perfiles` is called with two profile paths
- **THEN** the `.tar.gz` contains both `<slug>.md` files and a `manifest.json`
  whose `perfiles` lists both entries with their `entidad` and a
  `fecha_creacion` timestamp

#### Scenario: stripping empties only the references section
- **WHEN** `empaquetar_perfiles` is called with `strip_refs=True` on a profile
  with curated sections and reference lines
- **THEN** the packaged copy keeps the frontmatter and every section byte for
  byte except `## Referencias`, which holds only the placeholder, and the
  source file is unchanged

#### Scenario: unpacking writes new profiles byte-identical
- **WHEN** `desempaquetar_perfiles` targets a directory without that profile
- **THEN** the written file is byte-identical to the packaged one

#### Scenario: unpacking merges into an existing profile without touching its body
- **WHEN** `desempaquetar_perfiles` targets an existing local profile with its
  own variantes, obras and references
- **THEN** the written file keeps the local body byte for byte, unions obras by
  slug with the local entry winning, and merges variantes with the local forms
  winning

#### Scenario: unsafe archive entries are rejected
- **WHEN** the archive contains a member named `../evil.md`
- **THEN** `ValueError` is raised and nothing is written to `destino`

#### Scenario: a missing manifest is rejected
- **WHEN** the archive has no `manifest.json`
- **THEN** `ValueError` is raised and nothing is written to `destino`
