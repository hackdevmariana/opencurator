# Design: add-link-command

## Context
`RelacionMetadata` (from add-metadata-schemas) already lives in
`DocumentoMetadata.relaciones`, but it has no consumers in core or CLI, no canonical
type set (`tipo` is free text), no `nota`, and no data exists in real projects
(verified). The curator needs a cheap way to record explicit typed links — the
seed of the knowledge graph an agent will navigate later.

## Goals / Non-Goals
**Goals:**
- One validated model for a typed link, with optional traceability (who proposed
  it, in what validation state) so "verified in the official doc" vs "suggested
  by an AI" stays representable.
- Pure core functions; the CLI stays a thin adapter (no resolution, no writes of
  its own, no config, no LLM).
- Relation counts visible in `oc stats`.

**Non-Goals (documented for the future `oc analyze-relations` change):**
- Graph traversal / path finding between documents.
- Automatic relation detection (the AI-proposed `origen="ia"`, `estado="propuesto"`
  flow) and its review command.
- Exposing relations over MCP.
- Editing or deleting existing relations (`oc link` only appends).

## Decisions
1. **Single model, traceability folded in**: `Relacion(destino, tipo, nota=None,
   origen=None, estado=None, justificacion=None)` with `extra="forbid"`.
   `RelacionMetadata` is removed and the `relacion-schema` capability is MODIFIED;
   its 12 tests are rewritten in FASE 2 (no real data, no consumers — verified).
   `nota` is the curator-facing annotation written by `oc link --nota`;
   `justificacion` is kept for parity with the old model and reserved for future
   AI justification.
2. **Validation via `Literal`** (chosen over free `str`): `tipo` in the 7 canonical
   types, `estado` in `propuesto|verificado|descartado`, `origen` in
   `manual|ia|importado`, all optional with `None` default; `destino` required and
   non-empty (rejects empty/whitespace-only). Defense in two layers: the schema
   rejects bad frontmatter on read; `añadir_relacion` raises its own `ValueError`
   listing the canonical types before constructing the model, so the user-facing
   message is the curated Spanish one.
3. **Canonical set lives in `schemas/relacion.py`**: `TIPOS_RELACION` is defined
   next to the `Literal` it backs, imported by `core.query` for its error message.
   The schema layer cannot import `core` (cycle), so this is the only placement
   with a single source of truth; the mandate's "constant in core" is honoured in
   spirit — the CLI never hardcodes it and `core.query` exposes it.
4. **`añadir_relacion(...) -> bool`**: `True` = created, `False` = identical link
   already existed (chosen over a controlled exception: a duplicate is a normal,
   non-error outcome and the CLI would otherwise need try/except for a yellow
   warning). Validation order: (1) `tipo` not in set → `ValueError` listing the
   canonical types, (2) resolve `destino` → `FileNotFoundError`, (3) resolve
   `origen` → `FileNotFoundError`, (4) both resolve to the same document →
   `ValueError` (`Un documento no puede relacionarse consigo mismo.`), (5) duplicate
   (same resolved destino id + tipo on the origin) → return `False` without
   writing, (6) append and rewrite the origin file. Any failure happens before the
   first write.
5. **Stored values**: `destino` is stored as the resolved document id (normalises
   stems); the new relation carries `origen="manual"` and `estado="verificado"`
   (the human validates at creation time — the AI flow will write
   `origen="ia"`/`estado="propuesto"` later); `nota` is stored as given;
   `justificacion` stays `None`.
6. **Body preservation**: exactly the `añadir_nota` round-trip —
   `to_frontmatter()` plus the body the resolver already stripped. The body text
   is unchanged (the established convention of this codebase); only the
   origin's frontmatter gains one list entry.
7. **Thin CLI**: `oc link` validates nothing itself; it calls
   `añadir_relacion(Path.cwd(), ...)` inside `@_manejar_errores` (OSError →
   `FileNotFoundError`, ValueError → red `Error:` exit 2), prints green
   `✓ Relación <tipo> creada: <origen> → <destino>` with the arguments AS TYPED
   (no second resolution pass — the CLI stays I/O-light) or yellow
   `La relación ya existe` on `False`, exit 0 in both cases. No `config.yaml`, no
   LLM anywhere in the path.
8. **Stats**: `Estadisticas` gains `relaciones_totales: int` and
   `relaciones_por_tipo: dict[str, int]` built in deterministic order (count
   descending, type ascending — insertion order of the dict). The `Documentos`
   panel gains the line `Relaciones totales: N` always, and the table
   `Por tipo de relación` only when at least one relation exists (an empty table
   would render headers with no rows); `_tabla_conteo` gains a `unidad` parameter
   (default `"Documentos"`) so the count column can read `Relaciones`.

## Risks / Trade-offs
- **Legacy frontmatter**: a hand-written relation with a `tipo` outside the
  canonical set would now fail validation and its document would be skipped as
  invalid by `listar_documentos`. Verified: no such data exists in real projects;
  the risk is accepted.
- **Literal rigour**: adding a new relation type or state requires a schema change
  (and a spec change) — intentional: the set is the contract.
- **Cross-links**: two documents may link to each other (only self-links are
  rejected) — desired for symmetric relations like `contrasta`.
- **Duplicate semantics**: same destino+tipo with a different `nota` is still a
  duplicate (returns `False`, no write); editing a nota is out of scope.

## Alternatives Rejected
- Extending `RelacionMetadata` by inheritance: drags `estado`/`origen` defaults
  (`sugerida`/`ia`) and the free `tipo` into the new contract.
- Composition (`Relacion.metadatos: RelacionMetadata`): two `destino`/`tipo` per
  link, risking inconsistency.
- Duplicate signalled by a controlled exception: forces try/except in the CLI for
  a normal outcome.
- Constant hardcoded in the CLI: forbidden by the mandate.
- Constant in `core/query.py` with an independent `Literal` in the schema: two
  copies of the list that can drift apart (rejected in favour of one source in
  `schemas/relacion.py`).
