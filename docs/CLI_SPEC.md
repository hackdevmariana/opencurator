# CLI Specification

OpenCurator provides a command-line interface for ingesting, curating,
validating and querying knowledge bases. All commands follow the pattern:

    oc <command> [subcommand] [arguments] [options]

This page is a user-facing summary. The normative, testable specification of
each command — including every scenario and exit code — is
[openspec/specs/cli-layer/spec.md](../openspec/specs/cli-layer/spec.md).

## Global Options

All commands accept:
- `--help`: Show help message and exit
- `--install-completion`: Install shell completion for current shell
- `--show-completion`: Show completion script for customization

## Commands

### oc setup

Detects the local LLM environment and generates a valid config.yaml.

```bash
oc setup
```

Behavior:
- Checks if Ollama is installed (via shutil.which) and lists its models
- Prompts for a local (Ollama) or external (OpenRouter/OpenAI) provider
- Generates config.yaml with the selected provider and model
- If config.yaml exists, asks for confirmation before overwriting;
  declining cancels the command without writing anything

Exit codes:
- 0: Success (including a cancelled overwrite)
- 2: Error (invalid external provider, permission denied, etc.)

### oc init [ruta]

Creates the project structure in the specified directory (default: current).

```bash
oc init
oc init /path/to/wiki
```

Creates:
- 00_inbox/ (documents pending review)
- 10_docs/ (verified documents)
- raw/ (original text with hashes)
- _meta/ (glossary, profiles, taxonomy)
- config.yaml (default LLM configuration)

Exit codes:
- 0: Success
- 2: Error (config.yaml already exists — it is never overwritten — or
  permission denied)

### oc ingest pdf <ruta>

Ingests one or more PDF files.

```bash
oc ingest pdf document.pdf
oc ingest pdf ./documents/
```

If ruta is a directory, processes all .pdf files in it; if no PDF is found,
the command fails with exit code 2. A single file prints a summary panel.

Pipeline:
1. Convert PDF to Markdown (via markitdown)
2. Save raw text to raw/<hash>.md
3. Extract metadata via LLM (using Golden Window strategy)
4. Assemble DocumentoMetadata with Pydantic validation
5. Write 00_inbox/<id>.md
6. Display Rich summary table (single file) or batch table (directory)

Exit codes:
- 0: Success
- 1: Batch run where at least one file failed (the rest are still ingested)
- 2: Error (file not found, LLM error, validation error)

### oc ingest url <url | archivo.txt>

Ingests content from a URL or from a `.txt` file with one URL per line
(blank lines and lines starting with `#` are ignored).

```bash
oc ingest url https://example.com/article
oc ingest url urls.txt
```

Pipeline:
1. Extract content via trafilatura
2. Save raw text to raw/<hash>.md
3. Extract metadata via LLM
4. Assemble and validate
5. Write 00_inbox/<id>.md

A directory is rejected with exit code 2; to ingest several pages, pass a
`.txt` list.

Exit codes:
- 0: Success
- 1: Batch run where at least one URL failed
- 2: Error (download failed, extraction failed, validation error)

### oc validate

Validates all Markdown files in 00_inbox/ and 10_docs/.

```bash
oc validate
```

Behavior:
- Reads all *.md files in both directories
- Parses YAML frontmatter
- Validates against DocumentoMetadata schema
- Displays Rich table with status per file
- Shows totals (valid vs errors)

Exit codes:
- 0: All documents valid
- 1: At least one document has validation errors
- 2: Error (project directories not found — run `oc init` first — or
  permission denied)

### oc generate glossary [--retry-failed]

Builds `_meta/glosario.md` from the concepts declared by the documents in
00_inbox/ and 10_docs/.

```bash
oc generate glossary
oc generate glossary --retry-failed
```

Behavior:
- Reads every valid document; files with invalid frontmatter are reported
  and skipped
- Groups concepts across documents (merging equivalent terms)
- Asks the configured LLM for one definition per unique term, with a
  progress bar
- Writes `_meta/glosario.md` (overwriting the previous one), with terms,
  definitions and references to the documents that use them
- `--retry-failed` keeps the definitions already present and regenerates
  only the terms left with the placeholder `_(definición no disponible)_`;
  it requires an existing glossary

Exit codes:
- 0: Success, including when there are no documents, the documents declare
  no concepts, or `--retry-failed` finds nothing to retry
- 1: One or more definitions failed (the glossary is still written with
  placeholders)
- 2: Error (no config.yaml/project, `--retry-failed` without an existing
  glossary, LLM error)

### oc generate profile <nombre_entidad> [--quick]

Builds `_meta/perfiles/<slug>.md` from the mentions of an entity.

```bash
oc generate profile "Murray N. Rothbard"
oc generate profile "Ludwig von Mises" --quick
```

Behavior:
- Searches every valid document (frontmatter fields and body) for the
  entity, tolerating case, accents, middle initials, particles ("von", "de")
  and hyphens
- Extracts the entity's works from document metadata and de-duplicates them
  with the LLM
- Generates profile sections with the LLM: summary, key ideas and works
  (three calls); `--quick` makes a single call, for entities with one or two
  mentions
- Writes the Markdown profile with an `entidad:` frontmatter and links to
  the source documents

Exit codes:
- 0: Success
- 1: One or more sections failed (the profile is still written with what
  could be generated)
- 2: Error (entity not found in any document, missing argument, no
  config.yaml/project)

### oc normalize [ruta] [--page-numbering] [--line-breaks] [--dry-run]

Cleans artificial line breaks and page numbering in document bodies.

```bash
oc normalize
oc normalize 00_inbox/my-document.md
oc normalize 10_docs/
oc normalize --line-breaks --dry-run
```

Behavior:
- With no argument, processes every document in 00_inbox/ and 10_docs/;
  `ruta` may be a single `.md` file or a directory (its direct `*.md` children)
- Only the body is touched: the frontmatter is never rewritten and fenced
  code blocks are never modified
- Rules: join lines split mid-sentence, rejoin hyphenated word splits
  (`exam-\nple`), and remove lines that consist only of numbers
- `--page-numbering` or `--line-breaks` restrict the run to that single rule;
  with neither or both, all rules are applied
- After rewriting a body, `hash_cuerpo` is recalculated
- Files without valid frontmatter are reported and skipped
- `--dry-run` prints a unified diff and writes nothing
- Prints `Archivos procesados: N · Modificados: M`

Exit codes:
- 0: Success (including when nothing needed changes)
- 2: Error (path does not exist, permission denied)

### oc checknames [--dry-run] [--directory DIR] [--limit N]

Reviews and renames documents manually, one at a time.

```bash
oc checknames
oc checknames --directory 10_docs --limit 5
oc checknames --dry-run
```

Behavior:
- Requires an interactive terminal (it renders a menu per file)
- Shows a preview of the body and offers: 1 keep the current name, 2 rename
  from scratch, 3 edit the current name, 4 skip the file, 5 quit
- Rejects empty names, names containing `()[]{}\/#?*:'"<>|`, names ending in
  a space or an underscore, and (when renaming from scratch) a name equal to
  the current one
- Asks for confirmation before overwriting an existing file
- Renames the file and rewrites the frontmatter `id:` to the new slug
- `--directory` reviews only the direct `*.md` children of that directory;
  `--limit` reviews only the first N files; `--dry-run` prints the planned
  rename and id change without touching anything
- Ends with a summary: reviewed, kept, renamed, edited and skipped counts

Exit codes:
- 0: Normal completion, including quitting with option 5 or having no
  documents to review
- 2: Error (no interactive terminal, directory does not exist,
  `--limit` lower than 1)

### oc rename <ruta> [--all] [--dry-run] [--yes]

Normalises file names, preserving accents and letter case.

```bash
oc rename 00_inbox/
oc rename raw/ --all
oc rename "00_inbox/Socialismo y libertad.pdf" --dry-run
```

Behavior:
- Removes the characters `()[]{}\/#?*:'"<>|`, replaces spaces with
  underscores and trims leading/trailing `_` and `-`
- A single file is always included unless it is a YAML file, which is
  rejected
- A directory processes only its direct PDF children; `--all` includes every
  other file type. Dotfiles and YAML files are always skipped
- Collisions never overwrite an existing file: the rename gets a numeric
  suffix (`document-1.pdf`, `document-2.pdf`, ...)
- Shows a before/after table and asks for confirmation unless `--yes`;
  `--dry-run` prints the table without renaming
- Does not modify frontmatter ids. To rename and keep `id:` in sync, use
  `oc checknames`

Exit codes:
- 0: Success, nothing to rename, or cancelled by the user
- 2: Error (path does not exist, a YAML file was passed directly)

### oc deduplicate [--remove-oldest] [--dry-run]

Detects documents sharing the same `hash_cuerpo` and deletes the repeats.

```bash
oc deduplicate
oc deduplicate --dry-run
oc deduplicate --remove-oldest
```

Behavior:
- Groups documents by `hash_cuerpo`; files with invalid frontmatter or
  without a body hash are reported and skipped
- For each group, shows the candidates with creation date and title and asks
  which file to keep
- `--remove-oldest` keeps the oldest `fecha_creacion` without asking (ties are
  resolved by file name); when stdin is not interactive the command behaves
  like `--remove-oldest`
- `--dry-run` shows the plan for every group and deletes nothing
- Ends with `Eliminados: N archivos · Conservados: M archivos`

Exit codes:
- 0: No duplicates, or duplicates were removed
- 1: Duplicates found but nothing was removed (`--dry-run`)
- 2: Error (execution error)

### oc search <consulta> [--campo CAMPO] [--limite N]

Searches the documents in 00_inbox/ and 10_docs/. Matching is delegated to
`core.query.buscar_documentos`; the CLI only formats the result.

```bash
oc search "cálculo económico"
oc search "rothbard" --campo autor
oc search "economía" --limite 5
```

Options:
- `--campo`: `texto` (default), `tags`, `conceptos` or `autor`. Values are
  passed to core unchanged; an invalid value fails with core's error message
- `--limite`: maximum number of rows to display (default 20). It does not
  change the reported total; values below 1 are an error

Behavior:
- Searches case- and accent-insensitively through core
- For the default `texto` field, matching covers the document title, body and
  the content of every note
- Displays a Rich table with the columns `id`, `titulo` and `snippet`; the
  snippet is the one produced by core, without extra truncation
- Ends with `Coincidencias: N`, where `N` is the total number of matches before
  applying `--limite`
- With no matches, prints the empty table, `(sin coincidencias)` and
  `Coincidencias: 0`

Exit codes:
- 0: Matches found, or no matches
- 2: Error (invalid `--campo`, `--limite` below 1, or project directories not
  found — run `oc init` first)

### oc note [documento] [contenido] [--file RUTA]

Appends a note to a document. Persistence is delegated to
`core.query.añadir_nota`; the note is stored in the document's frontmatter
with a UTC ISO-8601 timestamp. The command reads no `config.yaml` and never
calls the LLM.

```bash
oc note mi-doc "revisar página 12"
oc note mi-doc --file anotacion.txt
oc note
```

Arguments and options:
- `documento`: document id or file stem. When omitted, prompted as `Documento:`
- `contenido`: note text. When omitted, prompted as `Nota:`
- `--file`: read the note content from a UTF-8 text file (takes precedence over
  `contenido`)

Behavior:
- Prints `Nota añadida a <documento>` on success
- Notes accumulate across invocations in the order they are added
- Note content is searchable with `oc search --campo texto` (the default) and
  counted in `oc stats` as `Notas totales`

Exit codes:
- 0: Note appended
- 2: Error (empty content, unknown document, unreadable `--file`, or project
  directories not found — run `oc init` first)

### oc stats

Shows project metrics. It takes no arguments, reads no `config.yaml` and never
calls the LLM: all computation is delegated to `core.query.estadisticas()`.

```bash
oc stats
```

Behavior:
- Renders four Rich panels: `Documentos`, `Autores`, `Conceptos y tags` and
  `Glosario y perfiles`
- `Documentos` shows `Total: N`, `Notas totales: M` and the breakdowns `Por
  directorio` (always including `00_inbox` and `10_docs`), `Por estado` and
  `Por tipo`
- `Autores` shows the top 5 authors with their document counts. Name variants
  are grouped by normalized name and the label is the most frequent original
  form; frequency ties use the first appearance in route order
- `Conceptos y tags` shows the top 10 concepts and top 10 tags, each with the
  number of documents containing it
- `Glosario y perfiles` shows `Términos: N`,
  `Definiciones placeholder: M` and `Perfiles: P`. When `_meta/glosario.md` is
  missing, prints the yellow warning
  `Aviso: no existe '_meta/glosario.md'; se omite el bloque del glosario.`,
  omits the two glossary lines and still shows `Perfiles`
- A missing `_meta/perfiles/` directory is reported as `Perfiles: 0`

Exit codes:
- 0: Success, including an empty project or a missing glossary
- 2: Error (project directories not found — run `oc init` first)

### oc mcp [ruta]

Exposes the project as a read-only MCP server over stdio.

```bash
oc mcp
oc mcp /path/to/project
```

Behavior:
- Requires the optional extra: `pip install -e '.[mcp]'`
- The extra is pinned to `mcp>=1.2,<2` because the code uses the v1 API
  (`mcp.server.fastmcp.FastMCP`), renamed in mcp 2.x; with v2 the command
  would fail
- `ruta` defaults to the current working directory
- If the extra is missing or the path is invalid, prints an error to stderr
  and exits with code 2
- Never writes to stdout: stdout is the MCP protocol channel
- Registers six read-only query tools: `list_documents`, `read_document`,
  `get_document_metadata`, `search_documents`, `get_glossary`,
  `get_profile`. See [MCP.md](MCP.md) for their arguments, return values and
  error contract

Example client configuration:

```json
{
  "mcpServers": {
    "opencurator": {
      "command": "oc",
      "args": ["mcp", "/path/to/project"]
    }
  }
}
```

Exit codes:
- 0: The server ended normally
- 2: Error (the `mcp` extra is not installed, path does not exist)

## Configuration File (config.yaml)

Structure:

```yaml
version: "1.0"
llm:
  default_provider: ollama
  providers:
    ollama:
      enabled: true
      model: qwen2.5:7b
      base_url: http://localhost:11434
    openrouter:
      enabled: false
      model: deepseek/deepseek-chat-v3
      base_url: https://openrouter.ai/api/v1
      api_key_env: OPENROUTER_API_KEY
```

`api_key_env` is the name of the environment variable that holds the API
key; the key itself is never written to the file. The CLI validates this
file with Pydantic (`extra="forbid"`). If the structure is invalid, or the
default provider is missing or disabled, commands fail with a clear error
message.

## Error Handling

All commands follow these rules:
- Core exceptions (FileNotFoundError and other OSError, Pydantic
  ValidationError, ValueError) are caught and displayed as red messages,
  without Python tracebacks
- Exit code 2 indicates execution errors
- Exit code 1 indicates partial failures: validation errors (`oc validate`),
  failed elements in a batch (`oc ingest`), failed definitions or sections
  (`oc generate`), or duplicates left untouched (`oc deduplicate --dry-run`)
- Exit code 0 indicates success

Example error output:

```text
Error: La respuesta del LLM no es JSON valido: Expecting value: line 1 column 1
```

## Shell Completion

OpenCurator supports shell completion for bash, zsh, and fish.

Install completion:

```bash
oc --install-completion
```

Show completion script:

```bash
oc --show-completion
```
