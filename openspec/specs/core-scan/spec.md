# core-scan Specification

## Purpose
TBD - created by archiving change add-scan-command. Update Purpose after archive.
## Requirements
### Requirement: the core MUST extract entity candidates from Markdown link syntax deterministically
`core/scan.py` MUST be the single implementation of link-based entity
extraction: it MUST find Obsidian wikilinks `[[Target]]` and
`[[Target|Alias]]` and inline markers `$Name$`, MUST NOT call an LLM, and
MUST return candidates in first-occurrence order. For a wikilink the alias
after the first `|` and the anchor after the first `#` MUST be discarded
before use, so `[[Charles Murray|Mur]]` and `[[Charles Murray#Notas]]` both
yield `Charles Murray` while `[[#Sección]]` yields nothing; targets that are
empty, start with `^`, contain `/`, or end with a known file extension MUST
be skipped. For an inline marker the content MUST be skipped when it is
shorter than two characters or contains any of `\ = ^ _ { }` or an ASCII
digit, so LaTeX such as `$x^2$` is never treated as an entity. Text inside
fenced code blocks and inline code spans MUST NOT produce matches, while the
YAML frontmatter MUST be scanned. Candidates that fail `validar_entidad`
MUST be reported as warnings and MUST NOT abort the scan.

#### Scenario: wikilinks with alias and anchor yield the target
- **WHEN** the text contains `[[Charles Murray|Mur]]` and `[[Charles Murray#Notas]]`
- **THEN** both yield the candidate `Charles Murray` and the alias and anchor are discarded

#### Scenario: file-like, header-only and embed links are ignored
- **WHEN** the text contains `[[folder/note.md]]`, `[[#Sección]]`, `[[^bloque]]` and `![[imagen.png]]`
- **THEN** no candidate is produced from any of them

#### Scenario: LaTeX math is not an entity
- **WHEN** the text contains `$x^2$`, `$\alpha$` and `$Murray Rothbard$`
- **THEN** `Murray Rothbard` is the only candidate extracted

#### Scenario: code regions are excluded but frontmatter is scanned
- **WHEN** a file has `author: "[[Ada Lovelace]]"` in the frontmatter, `[[Ejemplo]]` inside a fenced block and `[[Otro]]` inside inline code
- **THEN** only `Ada Lovelace` is extracted from those regions

### Requirement: scan traversal MUST apply fixed exclusions and stable ordering
`seleccionar_archivos(ruta)` MUST accept a single `.md` file or a directory
and return the Markdown files to scan sorted ascending by path. Directory
traversal MUST be recursive and MUST prune every directory named `_meta`,
`_export`, `.obsidian`, `00_inbox` or `raw` at any depth; files whose
suffix is not `.md` (case-insensitive) MUST be ignored. The path passed
explicitly by the user MUST always be honored even when its own name is one
of the excluded names. Traversal MUST NOT depend on filesystem iteration
order.

#### Scenario: nested vault notes are included
- **WHEN** the walked tree contains `notas/a.md` and `notas/b.md`
- **THEN** both files are returned in ascending path order

#### Scenario: corpus and generated directories are pruned
- **WHEN** the tree contains `_meta/queue.md`, `00_inbox/doc/cap1.md`, `.obsidian/note.md`, `raw/x.md` and `10_docs/note.md`
- **THEN** only `10_docs/note.md` is returned

#### Scenario: a single file is accepted as-is
- **WHEN** `seleccionar_archivos` receives `notas/a.md`
- **THEN** it returns exactly that file

### Requirement: scan planning MUST deduplicate against profiles and the queue
`planificar_escaneo` MUST combine the extracted candidates with the project
state and return a frozen result whose counters satisfy
`unicas == curadas + en_cola + nuevas`, with `nuevas` in first-seen order.
An entity MUST be counted as already curated when
`perfil_existe(ruta_proyecto, tipo, entidad)` is true, reusing the shared
`normalizar_autor`/`slugificar` logic. An entity MUST be counted as already
queued when a queue item with the same
`(tipo, clave_entidad(tipo, entidad))` key exists in ANY of the five
states, reusing `clave_para_dedupe`; this MUST be stricter than
`añadir_item`, which only blocks active states, because scan is automatic
and MUST NOT append a duplicate line for an entity already in a terminal
state. Within one run an entity MUST be counted once, keeping its
first-seen spelling.

#### Scenario: a curated entity is skipped
- **WHEN** `_meta/perfiles/ada-lovelace.md` exists and the notes contain `[[Ada Lovelace]]`
- **THEN** the entity is counted as already curated and is not queued

#### Scenario: an entity in a terminal queue state is not duplicated
- **WHEN** the queue contains `- [x] [autor] Ada Lovelace — procesado: 2026-12-29 · borrador: _meta/queue_drafts/ada-lovelace.md` and the notes contain `[[Ada Lovelace]]`
- **THEN** the entity is counted as already queued and no line is appended

#### Scenario: the same entity in two files counts once
- **WHEN** `[[Charles Murray]]` appears in two different files
- **THEN** `enlaces` is 2, `unicas` is 1 and the first-seen spelling is the one queued

#### Scenario: a different type is not blocked by an existing item
- **WHEN** the queue contains `- [ ] [concepto] Entropía` and a scan with `--tipo autor` finds `[[Entropía]]`
- **THEN** the keys differ, so the entity is counted in `nuevas`

