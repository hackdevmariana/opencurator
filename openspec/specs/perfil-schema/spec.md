# perfil-schema Specification

## Purpose
TBD - created by archiving change add-queue-command. Update Purpose after archive.
## Requirements
### Requirement: PerfilDraft MUST validate draft profile frontmatter with a closed schema
The system MUST provide a Pydantic model `PerfilDraft` (and a nested `ObraDraft`
for works) that validates the frontmatter of queue-generated draft profiles with
`extra="forbid"`.

`PerfilDraft` MUST require: `entidad` (non-empty string), `tipo` (literal
`autor` | `obra` | `concepto`), `estado` (literal `pendiente_revision`),
`generado` (datetime, ISO 8601 UTC), and `origen` (literal `queue`). It MUST
accept optional `obras` (list of `ObraDraft`, default empty), `variantes` (list
of strings, default empty), `autor` (string or null, default null),
`candidatos_propuestos` (list of strings, default empty), and `contexto`
(string or null, default null).

`ObraDraft` MUST require `titulo` (non-empty string) and `origen` (literal
`ia`) and MUST reject unknown fields.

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

### Requirement: draft frontmatter validation MUST gate file persistence
The core MUST validate draft frontmatter with `PerfilDraft` before writing any
draft profile file. A draft whose frontmatter does not validate MUST NOT be
written to `_meta/queue_drafts/`; instead it MUST follow the item-error path
(raw diagnostic saved, queue item marked `error`).

#### Scenario: invalid frontmatter blocks persistence
- **WHEN** a generated draft has frontmatter that fails `PerfilDraft` validation
- **THEN** no file is written to `_meta/queue_drafts/` for that draft and the item is recorded as an error

#### Scenario: valid frontmatter allows persistence
- **WHEN** a generated draft has frontmatter that passes `PerfilDraft` validation
- **THEN** the draft file may be written to `_meta/queue_drafts/`

