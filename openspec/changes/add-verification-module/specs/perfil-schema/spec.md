## MODIFIED Requirements

### Requirement: PerfilDraft MUST validate draft profile frontmatter with a closed schema
The system MUST provide a Pydantic model `PerfilDraft` (and a nested `ObraDraft`
for works) that validates the frontmatter of queue-generated draft profiles with
`extra="forbid"`.

`PerfilDraft` MUST require: `entidad` (non-empty string), `tipo` (literal
`autor` | `obra` | `concepto`), `estado` (literal `pendiente_revision`),
`generado` (datetime, ISO 8601 UTC), and `origen` (literal `queue`). It MUST
accept optional `obras` (list of `ObraDraft`, default empty), `variantes` (list
of strings, default empty), `autor` (string or null, default null),
`candidatos_propuestos` (list of strings, default empty), `contexto` (string or
null, default null), and `verificacion` (a `VerificacionDraft` object or null,
default null).

`ObraDraft` MUST require `titulo` (non-empty string) and `origen` (literal
`ia`) and MUST reject unknown fields.

`VerificacionDraft` (nested, `extra="forbid"`) MUST require `verificado` (bool)
and `fecha_verificacion` (datetime). It MUST accept optional `wikidata_qid`
(string or null), `confianza` (literal `alta` | `media` | null),
`razon` (literal `verificacion_pendiente` | `sin_conexion` | `error_api` |
`entidad_no_encontrada_en_wikidata` | `candidatos_ambiguos` |
`autor_no_resuelto_para_crossref` | null),
`candidatos_wikidata` (list of strings, default empty),
`obras_no_verificadas` (bool, default false), and `obras` (list of
`ObraVerificada`, default empty).

When `verificacion` is `None` (default), serialization via
`to_frontmatter()` / `model_dump(exclude_none=True, ...)` MUST omit the
`verificacion` key so that unverified queue drafts remain byte-identical to
their pre-verification form.

`ObraVerificada` (nested, `extra="forbid"`) MUST require `titulo` (non-empty
string) and `verificado` (bool). It MUST accept optional `wikidata_qid` (string
or null), `año` (int or null), `isbn` (string or null), `razon` (string or
null), and `marcado_como` (literal `ia_no_verificada` | null).

The model MUST reject an `autor` value when `tipo` is not `obra` (an author or
concept draft does not carry an obra-level author link in that field).

#### Scenario: a valid author draft frontmatter is accepted
- **WHEN** frontmatter contains `entidad`, `tipo: autor`, `estado: pendiente_revision`, `generado` UTC, `origen: queue`, and optional `variantes`/`obras`/`contexto`
- **THEN** `PerfilDraft` validates it

#### Scenario: a valid obra draft frontmatter carries autor
- **WHEN** frontmatter contains `tipo: obra` and `autor: "Werner Sombart"`
- **THEN** `PerfilDraft` validates it and preserves the author link

#### Scenario: autor on a non-obra draft is rejected
- **WHEN** frontmatter contains `tipo: autor` and a non-null `autor`
- **THEN** validation fails

#### Scenario: unknown fields are rejected
- **WHEN** frontmatter contains a field not declared by the schema
- **THEN** validation fails because of `extra="forbid"`

#### Scenario: missing required fields are rejected
- **WHEN** frontmatter omits `entidad`, `tipo`, `estado`, `generado`, or `origen`
- **THEN** validation fails

#### Scenario: a valid verification block is accepted
- **WHEN** frontmatter contains a `verificacion` object with `verificado: true`, `fecha_verificacion` UTC, `wikidata_qid`, `confianza: alta`, and a verified `obras` list
- **THEN** `PerfilDraft` validates it and preserves the verification data

#### Scenario: an invalid verification block is rejected
- **WHEN** a `verificacion` object omits `verificado` or contains an unknown nested field
- **THEN** validation fails because of required fields / `extra="forbid"`

#### Scenario: a None verification is omitted from serialization
- **WHEN** a `PerfilDraft` has `verificacion=None` (default)
- **THEN** `to_frontmatter()` output does not contain a `verificacion` key
