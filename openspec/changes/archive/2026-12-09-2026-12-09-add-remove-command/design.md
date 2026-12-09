# Design: add-remove-command

## Context
Documents point at each other through `relaciones[].destino` (typed links)
and `basado_en[].documento_id` (provenance dependencies). Deleting a file
outside the tool leaves both dangling: stats, search and validate keep
working but the graph lies. The delete must be a first-class, graph-aware
operation with a pure core and a thin, confirmed CLI.

## Goals / Non-Goals
**Goals:**
- One command that either refuses to create dangling references or purges
  them atomically with the delete.
- Deterministic, offline, pure core; all I/O confined to two functions.

**Non-Goals:**
- Deleting the chapter folders created by `oc split` (`<id>/`): those `.md`
  files are not even visible to `rutas_documentos` (non-recursive glob) and
  the folder is provenance of a split, not part of the graph.
- Cleaning `_meta/candidates.json` or `propuestas.json`: both are
  regenerable (`oc detect-candidates`, `oc review-relations`).
- Bulk or pattern deletes (one document per invocation) and any trash/undo
  (the unlink is permanent; confirmation and `--yes` are the safety).
- Regenerating `_meta/` artifacts (glosario, perfiles) after a delete.

## Decisions
1. **Two deltas**: `core-query` is MODIFIED — the umbrella requirement "core
   MUST provide pure query functions over a project base" gains the two
   functions (same technique as add-review-relations: full base requirement
   6–256 + new sentences at the end of the statement + new scenarios);
   `cli-layer` is ADDED with the new requirement "the CLI MUST expose a
   remove command".
2. **`referencias_entrantes`**: resolves by id or stem (`_resolver_documento`),
   scans the valid documents (invalid frontmatter skipped as
   `listar_documentos`), collects (a) `relaciones[i].destino == id` and
   (b) `basado_en[i].documento_id == id` as `ReferenciaEntrante(documento_origen,
   tipo_referencia, indice)` frozen records ordered by
   `(documento_origen, tipo_referencia, indice)` (so `basado_en` precedes
   `relacion` inside one origin). Self-references cannot arise through
   `añadir_relacion` (rejected) and are not special-cased.
3. **`eliminar_documento` order**: resolve → compute references →
   `cascade=False` with references → `ValueError` (nothing written);
   otherwise purge (only when `cascade=True`) and **unlink last** — if a
   purge write fails the target document is still there, so the operation
   never halves the delete while leaving dangling links.
4. **Purge rewrite**: each affected origin is reloaded, the referenced
   entries are deleted by descending index (per list: `relaciones`, then
   `basado_en`), and the file is rewritten with the exact `añadir_nota`
   round-trip `to_frontmatter()` + `"\n" + cuerpo + "\n"` — the Markdown
   body is preserved unchanged (asserted with the same
   `leer_documento(...)[1]` comparison used for `añadir_nota`). Only the
   frontmatter of affected documents changes; the deleted file disappears.
5. **Chapters (literal reading of the mandate)**: documents whose
   `libro_original` equals the resolved id are NOT deleted and NOT
   rewritten by the purge; `libro_original` is never scrubbed — it stays as
   historical provenance of a deleted source, exactly like
   `fuentes[].archivo_original` naming PDFs that are not in the repo. In
   realistic data chapters never reference their own original (they are
   copies of its metadata, which cannot self-reference), so this rule does
   not change any count; it is a guarantee for manually edited chapters
   (see Risks for the alternative).
6. **Single error text**: the CLI pre-checks with `referencias_entrantes`
   only to decide whether to prompt, and when references exist without
   `--cascade` it delegates to `eliminar_documento` so the canonical core
   `ValueError` (counts + `--cascade` hint) is what the user sees — no
   duplicated message between layers, no prompt before failing.
7. **CLI flow**: `leer_metadatos` (unknown document / missing project → red
   exit 2, `oc init`) → pre-check → `typer.confirm("¿Eliminar '<id>'?")`
   unless `--yes` → negative answer prints yellow
   `Cancelado. No se eliminó ningún archivo.` and exits 0 without writing →
   `eliminar_documento(..., cascade=cascade)` → green
   `✓ Documento '<id>' eliminado; N referencias purgadas en M documentos`
   (with `0`/`0` when nothing was purged). All errors flow through
   `_manejar_errores` (exit 2).
8. **No config, no LLM**: the command only touches `core.query`; `_meta/`
   and `_export/` are never read or written.

## Risks
- **Manual chapter → original reference**: under Decision 5 it survives the
  delete (dangling, accepted as provenance like `libro_original` itself)
  and `referencias_purgadas` counts only what was actually purged. The
  alternative (purge chapters too, prioritising total graph integrity over
  the literal "no se modifican") is available if the user vetoes.
- **Frontmatter normalisation**: rewriting an affected document re-serialises
  its frontmatter through `to_frontmatter()` (established pattern; field
  values are preserved, YAML formatting is canonicalised).
- **Stale `_meta/` artifacts**: glosario/perfiles/candidates may still
  mention the deleted document until regenerated (non-goal).
