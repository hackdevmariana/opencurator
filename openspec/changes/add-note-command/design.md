# Design: add-note-command

## Context
OpenCurator documents are Markdown files whose YAML frontmatter is validated by `DocumentoMetadata` (`schemas/documento.py`) and queried by pure functions in `core/query.py`. The CLI (`cli/main.py`) delegates every computation to core and only renders Rich output. Notes must follow the same layering: schema in `schemas/`, logic in `core/`, rendering in `cli/`.

## Goals / Non-Goals
**Goals:**
- Persist per-document notes in the document's own frontmatter (portable, versioned with the file).
- Expose `oc note` with argument, `--file` and interactive input modes.
- Make note content searchable via `oc search --campo texto` and count notes in `oc stats`.

**Non-Goals:**
- Editing, deleting or annotating existing notes.
- Storing notes outside their documents (e.g. a `_meta/notas.md` sidecar).
- Exposing notes through the MCP server.

## Decisions
1. **Delta placement.** The `Nota` model is a new (ADDED) requirement in `documento-schema`; `oc note` is ADDED in `cli-layer` while the existing stats requirement is MODIFIED there; all core additions are folded into the single MODIFIED `core-query` requirement.
2. **Storage format.** Notes are a `notas:` YAML sequence in the frontmatter: each entry `{fecha: <ISO-8601 UTC string>, contenido: <string>}`. `fecha` is produced with `datetime.now(timezone.utc).isoformat()` at append time; entries accumulate in call order and `leer_notas` returns them in that same order.
3. **Rewrite strategy.** `añadir_nota` resolves the file with `_resolver_documento`, appends the `Nota` and writes `doc.to_frontmatter() + cuerpo_original`, preserving the Markdown body byte-for-byte. `to_markdown()` is deliberately NOT used: it would duplicate the `# titulo` heading already present in the body.
4. **Content precedence.** `--file <ruta>` (UTF-8 text) wins over the positional `contenido`, which wins over `Prompt.ask("Nota:")`. `Prompt.ask("Documento:")` runs only when the `documento` argument is absent. Empty or whitespace-only content from any source raises `ValueError` → red message, exit 2, no file written.
5. **Search integration.** `_texto_de_campo(..., campo="texto")` returns title + body + the `contenido` of every note, so snippets may include note text; `tags`, `conceptos` and `autor` are unchanged.
6. **Stats integration.** `Estadisticas` gains a required `notas_totales: int` (sum of `len(notas)` over valid documents). The `Documentos` panel prints `Notas totales: N` right after `Total: N`.
7. **Errors.** Unknown document → existing `FileNotFoundError("No existe el documento '<x>'.")` → exit 2; missing project → existing `oc init` message → exit 2; unreadable `--file` → `OSError` → exit 2. All via `_manejar_errores`; no LLM and no `config.yaml` read.
8. **Schema strictness.** `Nota` uses `extra="forbid"` and `contenido` with `min_length=1`, so hand-edited empty or unknown-field notes fail validation exactly like any other schema violation (the document becomes invalid and is skipped by queries).

## Risks / Trade-offs
- **Frontmatter rewrite normalizes YAML** (`to_frontmatter` re-dumps the model): key order follows the model and `None` fields are dropped. This is the pre-existing behaviour of any metadata write and is semantically neutral (optional fields keep their defaults).
- **`notas` grows the frontmatter** of annotated documents; the command is intended for short remarks, not long text.
- **`estadisticas` re-reads metadata per document** to count notes, consistent with its existing cost profile.

## Alternatives Rejected
- `_meta/notas.md` sidecar file: notes would desync from their documents and break file portability.
- Notes as body blockquotes (`> nota`): rejected — user decision to persist structured, machine-readable notes in the frontmatter.
- Rewriting with `to_markdown(cuerpo)`: duplicates the title heading.
