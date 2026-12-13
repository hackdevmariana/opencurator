# Spec delta: core-generation

## ADDED Requirements

### Requirement: profile merging MUST detect and unify duplicated author profiles
`core.generation.profile_merger` MUST expose
`detectar_duplicados(perfiles_dir)`, which reads the `*.md` profiles in
deterministic order and returns the groups of duplicates (one primary plus one
or more secondaries) together with the names of the profiles it could not
parse. Each profile is described by its frontmatter `entidad` and optional
`variantes`, normalized with the shared `normalizar_autor` helper; two
profiles are duplicates when the normalized entity of one equals the normalized
entity or any normalized variant of the other, in either direction. Groups MUST
be the connected components of those pairs, ordered deterministically. The
primary of a group MUST be the profile with the longest file slug, ties broken
by the largest body content.

It MUST also expose `fusionar_perfiles(grupo) -> PerfilFusionado`, which returns
the merged Markdown **without writing or deleting anything**: the frontmatter
keeps the primary `entidad` and `generado`, merges the `variantes` lists with
`mergear_variantes` and unions the `obras` lists deduplicated by
`slugificar(titulo)` keeping the primary entry on collision; the body sections
come from the primary unchanged, and `## Referencias` combines the primary and
secondary references deduplicated by link.

Neither function MAY write, delete or rename files.

#### Scenario: duplicates are detected through variants
- **WHEN** one profile declares entity `Mises` and another declares entity
  `Ludwig von Mises` with the variant `Mises`
- **THEN** `detectar_duplicados` returns a single group containing both

#### Scenario: normalization ignores accents, case and particles
- **WHEN** one profile declares entity `Ludwig von Mises` and another declares
  the variant `ludwig mises`
- **THEN** both profiles are considered duplicates

#### Scenario: chained similarities form one group
- **WHEN** profile A matches B and B matches C but A does not match C directly
- **THEN** the three profiles are returned in a single group

#### Scenario: the primary is the longest slug
- **WHEN** a group contains `mises.md` and `ludwig-von-mises.md`
- **THEN** `ludwig-von-mises.md` is the primary

#### Scenario: the primary breaks ties by body content
- **WHEN** two files of a group have slugs of equal length
- **THEN** the one with the largest body is the primary

#### Scenario: variants are merged without duplicates
- **WHEN** the primary declares `variantes: [Mises]` and the secondary
  `variantes: [mises, Ludwig Mises]`
- **THEN** the merged profile declares `Mises` and `Ludwig Mises` once each

#### Scenario: works are merged by title
- **WHEN** both profiles list the same work title and each lists one unique work
- **THEN** the merged frontmatter lists exactly two works, without duplicates

#### Scenario: the body is preserved and references are combined
- **WHEN** a group is merged
- **THEN** the primary `Resumen`, `Ideas clave / Contribuciones` and
  `Obras mencionadas` sections are byte-for-byte identical and `## Referencias`
  contains the union of both reference lists without repeated links

#### Scenario: merging never touches the filesystem
- **WHEN** `detectar_duplicados` and `fusionar_perfiles` run
- **THEN** every profile file keeps its original content and no file is
  created, deleted or renamed

#### Scenario: unparseable profiles are reported by name
- **WHEN** a file in `perfiles_dir` has no valid frontmatter or no `entidad`
- **THEN** it is not part of any group and its name is returned in the skipped
  list
