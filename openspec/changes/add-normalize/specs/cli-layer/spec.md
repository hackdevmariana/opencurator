## ADDED Requirements

### Requirement: the CLI MUST expose a normalize command
`oc normalize [ruta]` MUST clean the Markdown bodies of the `.md` files of
`00_inbox/` and `10_docs/` (or of the file or directory given as `ruta`) by
removing artificial line breaks, hyphenated word splits and page-numbering
lines, and MUST then rewrite the frontmatter `hash_cuerpo:` with
`DocumentoMetadata.calcular_hash` of the cleaned body. Only the body MAY be
cleaned: the frontmatter MUST be preserved byte for byte except for
`hash_cuerpo`. Cleaning MUST NOT alter lines inside fenced code blocks and
MUST NOT join a line with a following Markdown block start (`#`, `-`, `*`,
`+`, `>`, `|`, a backtick, `N.` or `N)`). `--page-numbering` MUST apply only
the page-numbering and blank-line collapsing rules; `--line-breaks` MUST
apply only the line-joining rules; when neither or both flags are given both
kinds of cleanup MUST be applied. `--dry-run` MUST NOT modify any file and
MUST show `Se normalizaría: <archivo>` with a unified diff of the body inside
a Rich `Panel`. Files without valid frontmatter MUST be reported as
`Omitido:` and left untouched. The command MUST print
`Archivos procesados: N · Modificados: M` and MUST exit 0 on a normal run; a
missing path MUST exit 2.

#### Scenario: default normalization cleans breaks, hyphens and pagination
- **WHEN** a document body contains `el ga-\nto`, `Pérez-\nReverte`, a line
  with only `42` and `esto es\nuna prueba`
- **THEN** the body becomes `el gato`, `Pérez-Reverte`, no page line and
  `esto es una prueba`, and `hash_cuerpo` is updated while every other
  frontmatter field stays unchanged

#### Scenario: --page-numbering only removes page lines
- **WHEN** `oc normalize --page-numbering` runs on a document with a `42` line
  and a `el ga-\nto` cut
- **THEN** the `42` line is removed and the hyphenated cut is preserved

#### Scenario: --line-breaks only joins lines
- **WHEN** `oc normalize --line-breaks` runs on a document with a `42` line
  and a `el ga-\nto` cut
- **THEN** the cut becomes `gato` and the `42` line is preserved

#### Scenario: --dry-run shows a diff without writing
- **WHEN** `oc normalize --dry-run` runs on a document that would change
- **THEN** no file is modified, `Se normalizaría: <archivo>` and a diff panel
  are displayed and `hash_cuerpo` stays the same

#### Scenario: markdown structure is preserved
- **WHEN** a body contains `Termina la frase.\n# Siguiente título` or a
  paragraph followed by a list item `- siguiente item`
- **THEN** the heading and the list item start their own lines

#### Scenario: fenced code is untouched
- **WHEN** a body contains a fenced code block with double spaces and hyphen
  cuts
- **THEN** the block content is byte-identical after normalization

#### Scenario: a single file can be given
- **WHEN** `oc normalize 00_inbox/doc.md` runs
- **THEN** only that file is processed

#### Scenario: a single directory can be given
- **WHEN** `oc normalize 10_docs` runs
- **THEN** only the `.md` files of that directory are processed

#### Scenario: files without frontmatter are skipped
- **WHEN** a `.md` file has no valid frontmatter
- **THEN** a yellow `Omitido:` warning is shown and the file is not modified

#### Scenario: a missing path fails clearly
- **WHEN** the given `ruta` does not exist
- **THEN** a red error is printed and the exit code is 2

#### Scenario: the summary reports totals
- **WHEN** the command finishes normally
- **THEN** `Archivos procesados: N · Modificados: M` is printed and the exit
  code is 0
