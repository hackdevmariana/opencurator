# Design: add-export-obsidian

## Context
Documents store relations in frontmatter (`relaciones:`) which Obsidian does
not render as links, and file names are ids, not titles. An export layer must
bridge that gap without becoming a second source of truth: it is a view, not a
pipeline stage.

## Goals / Non-Goals
**Goals:**
- A byte-faithful, non-destructive copy: same frontmatter (plus aliases), same
  body, only an appended relations section.
- Deterministic, offline, pure core with I/O confined to `exportar_obsidian`.
- Output outside the indexed directories so stats/search/validate ignore it.

**Non-Goals:**
- Importing back from Obsidian, sync, or keeping the export up to date
  (re-run the command).
- Exporting notes as separate files, or rewriting bodies (no H1/anchor fixes).
- Any change to `00_inbox/`, `10_docs/`, schemas or other commands.

## Decisions
1. **Two deltas**: `core-export` is a new capability → `## ADDED Requirements`;
   `cli-layer` gains the new requirement `the CLI MUST expose an export
   obsidian command` → also `## ADDED Requirements` (in OpenSpec, adding a
   requirement to an existing capability is an ADDED section — the capability
   file itself is modified when archived; this matches add-analyze-relations
   and add-link-command).
2. **Filename = document id** (`<id>.md`): ids are unique and slug-safe, so
   exports are stable across title edits; titles surface as `aliases` so
   `[[titulo]]` resolves in Obsidian too.
3. **Frontmatter is re-rendered from the model** with
   `meta.model_dump(exclude_none=True, mode="json")` — byte-identical to what
   `to_frontmatter()` writes (same YAML options) — with `aliases: [<titulo>]`
   inserted right after `titulo`. `aliases` is not a schema field
   (`extra="forbid"`), so exported files are intentionally NOT valid
   OpenCurator documents; they are a presentation layer and are never
   re-ingested (stats/search/validate do not read `_export/`).
4. **Body emission**: `leer_documento` returns the body already stripped and
   including the `# <titulo>` H1 (written by `to_markdown` into the body).
   Emitting `frontmatter + "\n\n" + cuerpo` reproduces the original file
   layout byte for byte (`---\n` + `\n\n` = the original `---\n\n\n`); the
   relations section is appended after one further blank line. The body
   returned by `leer_documento` is preserved byte for byte (leading/trailing
   whitespace was already normalized by that API).
5. **`titulos_destino` is built by `exportar_obsidian`** with `leer_metadatos`
   per distinct destination that resolves; destinations that raise
   `FileNotFoundError` (broken relations) stay out of the map, so the pure
   renderer falls back to `[[<destino>]]` with no alias — no I/O in the
   renderer.
6. **`omitidos` = files under `00_inbox/`+`10_docs/` minus valid documents**
   (`rutas_documentos` vs `listar_documentos`), matching how invalid
   frontmatter is skipped everywhere else.
7. **Zero valid documents**: `exportar_obsidian` returns `(0, omitidos)`
   BEFORE any `mkdir`, so the CLI can honour "no folder created"; the CLI then
   prints only the yellow `No hay documentos válidos que exportar` and exits 0
   (the omitidos aviso belongs to the success message, per the mandate).
8. **`--clean` deletes only top-level `*.md` inside the output folder**
   (`salida.glob("*.md")`) before writing — removes orphans of deleted
   documents without touching anything else; without it, same-name files are
   overwritten and nothing else is touched.
9. **CLI shape**: new typer sub-app `export_app` registered as `export`
   (mirrors `generate`/`ingest`); `--output` defaults to
   `Path("_export") / "obsidian"`, `--clean` is a flag; delegation only, all
   errors through `_manejar_errores` (missing project → exit 2 via `oc init`).
10. **`_export/` is invisible to the rest of the tool by construction**:
    `rutas_documentos` (used by stats, search, validate, ingestion) only walks
    `00_inbox/` and `10_docs/`.

## Risks
- **Titles containing `|` or `]]`** would break a wiki link — accepted
  (curated titles; the alias list in frontmatter is unaffected).
- **Files with trailing newlines** lose them on export (the `leer_documento`
  API strips the body) — accepted, content is identical.
- **Export drift**: the copy goes stale until re-run — accepted (re-run).
