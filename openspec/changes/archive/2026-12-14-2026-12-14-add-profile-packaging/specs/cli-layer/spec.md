# Spec delta: cli-layer

## ADDED Requirements

### Requirement: the CLI MUST expose an export profiles command
`oc export profiles [<entidad>...] [--all] [--strip-references] [--output <ruta>]` MUST share the universal layer of author profiles between federated wikis: it MUST NOT read `config.yaml` and MUST NOT make any LLM call. It MUST
require an initialized project (`_meta/` present), failing with the red `oc
init` error and exit 2 otherwise. Selection MUST be explicit: names and
`--all` are mutually exclusive and at least one is required, otherwise the
command MUST fail with a red error and exit 2. With `--all` it MUST select
every `*.md` in `_meta/perfiles/`; with names it MUST resolve each name to
`<slug>.md` via `generar_id` with a fallback to an exact case-insensitive match
of the frontmatter `entidad`, and any unresolved name MUST abort the whole
export with a red `Error: No se encontró el perfil '<nombre>'.` and exit 2
without creating the package. It MUST delegate to
`core.generation.packaging.empaquetar_perfiles(rutas, output, strip_refs)`
which writes a `.tar.gz` containing the selected profiles and a
`manifest.json` with the creation date and the list of included profiles; the
default output is `_export/perfiles.tar.gz`, `--output <ruta>` overrides it and
missing parent directories MUST be created. When `--strip-references` is given,
every packaged profile MUST have its `## Referencias` section emptied and
replaced with the placeholder `_(Las referencias se generarán al ejecutar oc
enrich-profiles en esta wiki)_`, keeping the heading and every other section
byte for byte; without the flag profiles MUST be packaged byte-identical. On
success it MUST print `✓ N perfiles exportados a <ruta>` (appending ` ·
referencias vaciadas` when stripping) and exit 0; with `--all` and no profiles
it MUST print the yellow `No hay perfiles para exportar`, MUST NOT create the
package and MUST exit 0. The source files under `_meta/perfiles/` MUST remain
byte-identical after the command.

#### Scenario: named profiles are packaged to the default path
- **WHEN** `oc export profiles "Ludwig von Mises"` runs in an initialized project
  where that profile exists
- **THEN** `_export/perfiles.tar.gz` exists, contains the profile and a
  `manifest.json` listing it, the green message names `_export/perfiles.tar.gz`,
  and the exit code is 0

#### Scenario: --all packages every profile with a manifest
- **WHEN** `oc export profiles --all` runs with two profiles in `_meta/perfiles/`
- **THEN** the package contains both `.md` files and a `manifest.json` with the
  creation date and both entries, and the exit code is 0

#### Scenario: --strip-references empties only the references section
- **WHEN** `oc export profiles "Ludwig von Mises" --strip-references` runs
- **THEN** the packaged profile keeps `## Resumen`, `## Ideas clave /
  Contribuciones` and `## Obras mencionadas` byte for byte, its `## Referencias`
  contains only the placeholder `_(Las referencias se generarán al ejecutar oc
  enrich-profiles en esta wiki)_`, and the exit code is 0

#### Scenario: an unknown name aborts the export
- **WHEN** `oc export profiles "Entidad Fantasma"` runs
- **THEN** a red error names the entity, no package is created, and the exit
  code is 2

#### Scenario: export requires an explicit selection
- **WHEN** `oc export profiles` runs with no names and no `--all`
- **THEN** a red error asks for entities or `--all` and the exit code is 2

#### Scenario: --all with no profiles exports nothing
- **WHEN** `oc export profiles --all` runs with an empty `_meta/perfiles/`
- **THEN** the yellow message `No hay perfiles para exportar` is printed, no
  package is created, and the exit code is 0

#### Scenario: export requires an initialized project
- **WHEN** `oc export profiles --all` runs without `_meta/`
- **THEN** a red error suggests running `oc init` and the exit code is 2

#### Scenario: export does not require config and leaves sources untouched
- **WHEN** `oc export profiles "Ludwig von Mises"` runs in an initialized
  project without `config.yaml`
- **THEN** the package is written with exit code 0 and every source file in
  `_meta/perfiles/` is byte-identical to before

### Requirement: the CLI MUST expose an import profiles command
`oc import profiles <archivo.tar.gz>` MUST import a package produced by `oc export profiles` into `_meta/perfiles/` without reading `config.yaml` and without any LLM call. It MUST require an initialized project (`_meta/`
present), failing with the red `oc init` error and exit 2 otherwise. It MUST
delegate to `core.generation.packaging.desempaquetar_perfiles(archivo,
destino)` with `destino = _meta/perfiles/`. A missing or unreadable package, a
missing or malformed `manifest.json`, unsafe entries (absolute paths, `..`,
symlinks, duplicates, files other than `*.md` or the manifest) or any profile
that fails to parse MUST abort with a red error and exit 2 before writing
anything. Existing profiles MUST NOT be overwritten: when the destination
exists, only `variantes` (merged with `mergear_variantes`, existing entries
winning) and `obras` (union by `slugificar(titulo)`, the existing entry
winning) are merged into the local profile, while the local body — including
its `## Referencias` — is preserved byte for byte; incoming reference entries
MUST NOT be imported. When the destination does not exist the incoming file is
written as-is. On success it MUST print `✓ Importados: N nuevos · M fusionados`
and exit 0; when every incoming profile is already identical to the local one
it MUST print the yellow `No hay perfiles nuevos que importar.` and exit 0.

#### Scenario: new profiles are written as-is
- **WHEN** `oc import profiles paquete.tar.gz` runs with two profiles absent
  locally
- **THEN** both files exist under `_meta/perfiles/`, the green summary says
  `✓ Importados: 2 nuevos · 0 fusionados`, and the exit code is 0

#### Scenario: an existing profile is merged, not overwritten
- **WHEN** the local `mises.md` has curated `variantes`, `obras` and reference
  lines and the package contains a richer `mises.md`
- **THEN** the local file keeps its body and references byte for byte, gains
  the incoming variantes and obras with local entries winning, the summary says
  `0 nuevos · 1 fusionados`, and the exit code is 0

#### Scenario: an invalid package writes nothing
- **WHEN** the `.tar.gz` has no `manifest.json`
- **THEN** a red error reports the invalid package, no file is created or
  modified under `_meta/perfiles/`, and the exit code is 2

#### Scenario: import requires an initialized project
- **WHEN** `oc import profiles paquete.tar.gz` runs without `_meta/`
- **THEN** a red error suggests running `oc init` and the exit code is 2

#### Scenario: import does not require config
- **WHEN** `oc import profiles paquete.tar.gz` runs in an initialized project
  without `config.yaml`
- **THEN** the profiles are imported and the exit code is 0

#### Scenario: nothing to import reports yellow and exits 0
- **WHEN** every packaged profile is already identical to the local one
- **THEN** the yellow message `No hay perfiles nuevos que importar.` is printed
  and the exit code is 0
