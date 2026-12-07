# core-query Specification

## Purpose
TBD - created by archiving change add-mcp-server. Update Purpose after archive.
## Requirements
### Requirement: core MUST provide pure query functions over a project base
The `core.query` module MUST expose pure functions (no Rich/Typer dependency)
that read an OpenCurator project rooted at `base: Path`. `rutas_documentos`
MUST return the sorted `.md` files under `00_inbox/` and `10_docs/` and MUST
raise `FileNotFoundError` with a message that tells the user to run `oc init`
when neither directory exists. `listar_documentos(base, tipo=None)` MUST
return `ResumenDocumento` records (id, titulo, tipo, estado_revision,
ruta_relativa) ordered by id, MUST omit files with invalid frontmatter and
MUST filter by `tipo` when given. `leer_documento(base, id_o_nombre)` MUST
resolve a document by exact id or by file stem, MUST return
`(DocumentoMetadata, cuerpo)` and MUST raise `FileNotFoundError` when no
document matches. `leer_metadatos` MUST resolve the same way and return only
the validated metadata. `buscar_documentos(base, consulta, campo="texto")`
MUST accept `campo` in `{texto, tags, conceptos, autor}` (otherwise
`ValueError`), MUST search case- and accent-insensitively (`texto` searches
title and body), and MUST return `ResultadoBusqueda` records with a ~200
character snippet around the first match. `leer_glosario(base)` MUST return
`EntradaGlosario` records with the original section title and the definition
parsed by `parsear_glosario` and MUST raise `FileNotFoundError` when
`_meta/glosario.md` is missing. `leer_perfil(base, entidad_o_slug)` MUST
resolve by exact slug first and, when absent, MUST fall back to matching the
normalized `entidad` field in the frontmatter of profiles under
`_meta/perfiles/` (using the same author-name normalization as profile
generation); it MUST return the profile Markdown content or `None` only when
neither matches.

#### Scenario: listar_documentos returns summaries and skips invalid files
- **WHEN** the project has two valid documents and one file with invalid frontmatter
- **THEN** `listar_documentos` returns two summaries ordered by id and does not raise

#### Scenario: listar_documentos filters by tipo
- **WHEN** `listar_documentos(base, tipo="fuente")` is called
- **THEN** only documents whose `tipo` is `fuente` are returned

#### Scenario: rutas_documentos fails without project directories
- **WHEN** neither `00_inbox/` nor `10_docs/` exists under `base`
- **THEN** a `FileNotFoundError` mentioning `oc init` is raised

#### Scenario: leer_documento resolves by id and by stem
- **WHEN** a document file `otro-nombre.md` has frontmatter id `mi-doc`
- **THEN** `leer_documento(base, "mi-doc")` resolves by id and `leer_documento(base, "otro-nombre")` resolves by file stem, and both return the same metadata and body

#### Scenario: leer_documento raises for an unknown document
- **WHEN** no document matches the given id or name
- **THEN** `leer_documento` raises `FileNotFoundError`

#### Scenario: buscar_documentos finds accent-insensitive text with a snippet
- **WHEN** the body contains `acción humana` and the query is `accion`
- **THEN** the result includes the document with a snippet containing the match

#### Scenario: buscar_documentos rejects an unknown campo
- **WHEN** `buscar_documentos` is called with `campo="titulo"`
- **THEN** a `ValueError` is raised

#### Scenario: leer_glosario returns original terms
- **WHEN** `_meta/glosario.md` contains a section `### Acción humana`
- **THEN** `leer_glosario` returns an entry whose `termino` is `Acción humana` and whose definition comes from the glossary

#### Scenario: leer_perfil returns content or None
- **WHEN** a profile exists for `Ludwig von Mises` but not for `Otra`
- **THEN** `leer_perfil(base, "Ludwig von Mises")` returns the Markdown and `leer_perfil(base, "Otra")` returns `None`

#### Scenario: leer_perfil resolves a name variant
- **WHEN** only `murray-n-rothbard.md` exists with frontmatter entity `Murray N. Rothbard` and the query is `Murray Rothbard`
- **THEN** `leer_perfil(base, "Murray Rothbard")` returns that profile's Markdown

