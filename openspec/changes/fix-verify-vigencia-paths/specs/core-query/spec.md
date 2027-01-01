## MODIFIED Requirements

### Requirement: vigencia MUST be updatable through a pure core function
`core.query` MUST expose the pure function `actualizar_vigencia(base,
id_o_nombre, *, fuente=None, confianza="medio", caduca_en=None,
verificado_por="manual", ahora=None) -> DocumentoMetadata` with no Rich/Typer
dependency. It MUST resolve the target document using this order: (a) when
`id_o_nombre` is a path-like argument (contains a path separator or ends with
`.md`, case-insensitive) that resolves to an existing regular file (absolute as
given, relative resolved against `Path.cwd()`; symlinks followed), it MUST
treat it as a file-path candidate; (b) otherwise it MUST resolve by exact `id`
or file stem over the managed documents in `00_inbox/` and `10_docs/` (same
non-recursive set and deterministic order as today). A path candidate is a
recognized vigencia document only when it is a `*.md` file directly inside
`base/00_inbox/` or `base/10_docs/` and its frontmatter parses as a valid
`DocumentoMetadata`; this reuses the existing vigencia resolution/validation
rule and MUST NOT introduce a third definition.

On failure the function MUST raise `FileNotFoundError` with an actionable
message and MUST NOT write any file: for a path candidate that exists but is
not a recognized vigencia document, the message MUST be
`'<arg>' existe pero no es un documento de vigencia. Para verificarlo usa: oc verify --entity "<identidad>"`
when an identity can be derived (frontmatter `entidad` string when YAML parses
to a mapping with a non-empty `entidad`; otherwise the file stem), or
`'<arg>' existe pero no es un documento de vigencia.` when no identity can be
derived; for a path candidate directly inside `00_inbox/` or `10_docs/` whose
frontmatter fails the document contract, the message MUST be
`'<arg>' existe pero su frontmatter no es un documento válido.`; for a
non-candidate argument (including a path-like name that does not resolve to an
existing regular file) with no id/stem match, the message MUST be
`No existe el documento '<arg>'.` (byte-identical to today's contract). When
the project is missing it MUST raise `FileNotFoundError` mentioning `oc init`
before resolution. It MUST raise `ValueError` listing `alto`, `medio` and
`bajo` when `confianza` is outside that set, before any write.

On success it MUST set `vigencia.fecha_verificacion` to `ahora` (default
current UTC), `vigencia.estado` to `"vigente"`, `vigencia.nivel_confianza` to
`confianza` and `vigencia.verificado_por` to `verificado_por`;
`vigencia.fuente_verificacion` and `vigencia.caduca_en` MUST be set only when
the corresponding argument is given (previous values are kept otherwise). It
MUST rewrite only that file's frontmatter with the same `to_frontmatter()`
round-trip as `añadir_nota`, the Markdown body preserved byte for byte, and
MUST NOT modify any other file. It MUST NOT write `vigencia:` into drafts or
profiles and MUST NOT change the semantics of `_resolver_documento` used by
other commands.

#### Scenario: verify updates the tracing fields and preserves the body
- **WHEN** `actualizar_vigencia(base, "alfa", confianza="alto", fuente="https://ejemplo.org", verificado_por="luis")` runs on a document with a Markdown body
- **THEN** the frontmatter gains the current UTC `fecha_verificacion`, `estado: vigente`, `nivel_confianza: alto`, the fuente and `verificado_por: luis`, and the body is byte-identical

#### Scenario: fields not given are kept
- **WHEN** the document already holds `caduca_en` and `fuente_verificacion` and neither argument is passed
- **THEN** both previous values survive the update

#### Scenario: an invalid confianza fails without writing
- **WHEN** `confianza="altisimo"` is passed
- **THEN** a `ValueError` lists `alto`, `medio` and `bajo` and no file is modified

#### Scenario: unknown document or missing project fails
- **WHEN** the id does not exist, or neither `00_inbox/` nor `10_docs/` exists
- **THEN** `FileNotFoundError` is raised (the second mentioning `oc init`) and no file is modified

#### Scenario: an absolute path to a managed document is accepted
- **WHEN** `actualizar_vigencia(base, "<abs path to 10_docs/alfa.md>")` runs on a valid managed document
- **THEN** it updates that exact file's vigencia, preserves the body byte-identical, and returns the updated `DocumentoMetadata`

#### Scenario: a relative path to a managed document is accepted
- **WHEN** `actualizar_vigencia(base, "00_inbox/alfa.md")` runs from the project base context on a valid managed document
- **THEN** it updates that file and returns the updated `DocumentoMetadata`

#### Scenario: an existing non-document path fails with an actionable hint
- **WHEN** `actualizar_vigencia` is called with a path to an existing `_meta/queue_drafts/jesus-huerta-de-soto.md` that contains `entidad: "Jesús Huerta de Soto"`
- **THEN** it raises `FileNotFoundError` with message `'<arg>' existe pero no es un documento de vigencia. Para verificarlo usa: oc verify --entity "Jesús Huerta de Soto"` and writes no file

#### Scenario: an existing non-document path without entidad uses the stem
- **WHEN** `actualizar_vigencia` is called with a path to an existing `_meta/perfiles/friedrich-hayek.md` that has no `entidad`
- **THEN** it raises `FileNotFoundError` whose message ends with `oc verify --entity "friedrich-hayek"` and writes no file

#### Scenario: an existing managed-directory file with invalid frontmatter fails distinctly
- **WHEN** `actualizar_vigencia` is called with a path to an existing file directly inside `10_docs/` whose frontmatter is not a valid `DocumentoMetadata`
- **THEN** it raises `FileNotFoundError` with message `'<arg>' existe pero su frontmatter no es un documento válido.` and writes no file

#### Scenario: a non-existent path-like argument keeps the not-found contract
- **WHEN** `actualizar_vigencia` is called with `no/existe.md` and no such file exists and no id/stem matches
- **THEN** it raises `FileNotFoundError` with message `No existe el documento 'no/existe.md'.` (byte-identical to today)

#### Scenario: a non-path-like id keeps id/stem resolution
- **WHEN** `actualizar_vigencia` is called with `alfa` (no separator, no `.md` suffix)
- **THEN** it resolves by id/stem exactly as before and does not treat the argument as a path candidate
