## MODIFIED Requirements

### Requirement: the CLI MUST expose a verify command
`oc verify <documento> [--fuente URL] [--confianza alto|medio|bajo] [--caduca-en YYYY-MM-DD] [--verificador slug]` MUST be a subcommand that MUST NOT
call any LLM and MUST delegate the update to
`core.query.actualizar_vigencia`. It MUST parse `--caduca-en` as a calendar
date stored as the end of that UTC day (23:59:59), exiting 2 with a red error
when the value is not a valid `YYYY-MM-DD` date. `--confianza` MUST default to
`medio` and MUST accept only `alto`, `medio` and `bajo` (exit 2 listing the
three otherwise). `--verificador` MUST default to the slug of the `curador`
field of `config.yaml` when that config exists and defines a non-empty slug,
and to `manual` otherwise (a missing or unreadable config MUST NOT fail the
command). A missing project MUST exit 2 through the red `oc init` error. On
success it MUST print the green message `✓ Documento '<id>'
verificado (confianza: <nivel_confianza>)` and exit 0, with the Markdown body
byte-identical.

In vigencia mode (positional argumento present and no external-verification
flags), the CLI MUST resolve the argumento as follows, before delegating the
write:

- **Path-candidate rule (evaluated first):** the argumento is a path candidate
  when it is path-like — it contains a path separator (`/` or the OS separator)
  or ends with `.md` (case-insensitive) — **and** it resolves to an existing
  regular file (absolute as given; relative resolved against `Path.cwd()`;
  symlinks followed). Directories, broken symlinks and non-path-like arguments
  are NOT path candidates.
- **Recognized vigencia document:** a path candidate is a recognized vigencia
  document only when it is a `*.md` file directly inside `base/00_inbox/` or
  `base/10_docs/` (the same non-recursive managed-document set used by vigencia
  resolution) and its frontmatter parses as a valid `DocumentoMetadata`. The
  CLI/core MUST reuse this existing resolution rule and MUST NOT invent a third
  definition of "document".
- **Outcome (2) — recognized document:** apply vigencia to exactly that file
  (same tracing fields and body-byte-identical guarantee as today) and report
  success naming the document's frontmatter `id` (never the path).
- **Outcome (3) — existing file, not a recognized vigencia document:** exit 2
  with a red error and MUST NOT write any file and MUST NOT redirect to
  external verification mode. When the file is directly inside `00_inbox/` or
  `10_docs/` but fails the document frontmatter contract, the message MUST be
  `'<arg>' existe pero su frontmatter no es un documento válido.` (no
  `--entity` hint). Otherwise the message MUST be `'<arg>' existe pero no es un
  documento de vigencia. Para verificarlo usa: oc verify --entity "<identidad>"`
  when an identity can be derived, or `'<arg>' existe pero no es un documento de
  vigencia.` when it cannot. `<identidad>` MUST be the frontmatter `entidad`
  string when the YAML frontmatter parses to a mapping containing a non-empty
  string `entidad`; otherwise it MUST be the file stem. The hint MUST be
  concrete (never a generic placeholder) and MUST use the dry-run form (no
  `--apply`).
- **Outcome (1) — not a path candidate:** keep the current id/stem resolution
  unchanged (iterate `00_inbox/` sorted, then `10_docs/` sorted; first match by
  exact `id` or file stem wins). When no document matches, exit 2 with the
  red error `No existe el documento '<arg>'.` (byte-identical to today's
  message). The argumento MUST be echoed exactly as typed.

This path resolution applies ONLY to `oc verify` vigencia mode. It MUST NOT
change `_resolver_documento` semantics for other commands, MUST NOT change
external-verification routing, and MUST NOT write `vigencia:` into drafts or
profiles.

#### Scenario: verify updates the document
- **WHEN** `oc verify alfa --confianza alto --fuente https://ejemplo.org` runs on an existing document
- **THEN** its frontmatter gains the current UTC `fecha_verificacion`, `estado: vigente`, `nivel_confianza: alto` and the fuente, the body is byte-identical, the green message names `alfa` and the exit code is 0

#### Scenario: defaults are medio and manual without a config
- **WHEN** `oc verify alfa` runs in a project without `config.yaml`
- **THEN** `nivel_confianza` is `medio`, `verificado_por` is `manual` and the exit code is 0

#### Scenario: the curator slug comes from config
- **WHEN** `config.yaml` defines `curador: "Luis"` and `--verificador` is not passed
- **THEN** `verificado_por` is `luis`

#### Scenario: an invalid confianza exits 2 without writing
- **WHEN** `--confianza altisimo` is passed
- **THEN** a red error lists `alto`, `medio` and `bajo`, no file is modified and the exit code is 2

#### Scenario: an invalid --caduca-en exits 2
- **WHEN** `--caduca-en 2026-13-45` is passed
- **THEN** a red error explains the `YYYY-MM-DD` format and the exit code is 2

#### Scenario: unknown document or missing project fails
- **WHEN** the document does not exist, or neither `00_inbox/` nor `10_docs/` exists
- **THEN** the red error is shown and the exit code is 2

#### Scenario: an absolute path to a recognized document verifies that file
- **WHEN** `oc verify $(pwd)/10_docs/mi-doc.md` runs and that file is a valid managed document
- **THEN** vigencia is applied to exactly that file, the body is byte-identical, the green message names the document's frontmatter `id` (not the path), and the exit code is 0

#### Scenario: a relative path to a recognized document verifies that file
- **WHEN** `oc verify 00_inbox/mi-doc.md` runs from the project root and that file is a valid managed document
- **THEN** vigencia is applied to that file and the exit code is 0

#### Scenario: an existing non-document file fails with an actionable entity hint
- **WHEN** `oc verify _meta/queue_drafts/jesus-huerta-de-soto.md` runs and the file exists but is not a managed vigencia document
- **THEN** it exits 2 with red `Error: '_meta/queue_drafts/jesus-huerta-de-soto.md' existe pero no es un documento de vigencia. Para verificarlo usa: oc verify --entity "Jesús Huerta de Soto"` (identity taken from frontmatter `entidad`), the file is not modified, and it does NOT print `No existe el documento`

#### Scenario: an existing non-document without entidad falls back to the stem
- **WHEN** `oc verify _meta/perfiles/friedrich-hayek.md` runs and the file exists but has no `entidad` frontmatter field
- **THEN** it exits 2 with red `Error: '_meta/perfiles/friedrich-hayek.md' existe pero no es un documento de vigencia. Para verificarlo usa: oc verify --entity "friedrich-hayek"` and the file is not modified

#### Scenario: an existing managed-location file with invalid frontmatter fails honestly
- **WHEN** `oc verify 10_docs/roto.md` runs and the file is inside a managed directory but its frontmatter is not a valid document
- **THEN** it exits 2 with red `Error: '10_docs/roto.md' existe pero su frontmatter no es un documento válido.`, no `--entity` hint is printed, and the file is not modified

#### Scenario: a non-existent path keeps the current not-found error
- **WHEN** `oc verify no/existe.md` runs and no such file exists and no id/stem matches
- **THEN** it exits 2 with red `Error: No existe el documento 'no/existe.md'.` (byte-identical to today's message)

#### Scenario: a non-path-like argument keeps id/stem resolution
- **WHEN** `oc verify alfa` runs (no `/`, no `.md` suffix) even if an unrelated regular file named `alfa` exists in the cwd
- **THEN** resolution uses the existing id/stem lookup against managed documents (no ID shadowing)

#### Scenario: path resolution does not write vigencia into drafts or profiles
- **WHEN** a queue draft or profile under `_meta/` is passed as a path
- **THEN** the command fails with the non-document error and leaves the file byte-identical (no `vigencia:` key is added)
