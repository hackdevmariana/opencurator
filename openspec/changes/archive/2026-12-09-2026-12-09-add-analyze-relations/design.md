# Design: add-analyze-relations

## Context
add-link-command built the manual half: the `Relacion` model, `añadir_relacion`
and the `origen`/`estado` traceability fields, with `origen="ia"` +
`estado="propuesto"` reserved for AI suggestions that a human later verifies.
No code produces those suggestions yet. `oc analyze-relations` is that producer:
it proposes, never persists.

## Goals / Non-Goals
**Goals:**
- One pure core function; the CLI stays a thin adapter (config + provider +
  rendering only).
- Proposals are untrusted LLM output: they are filtered, never schema-validated
  into frontmatter.
- Deterministic output (stable order, stable filters) so tests and reviews are
  reproducible.

**Non-Goals (documented for future changes):**
- Applying/verifying proposals (a future review flow turning them into
  `estado="verificado"` links via `añadir_relacion`).
- Graph traversal or path finding.
- Exposing analysis over MCP.
- Chunking huge projects into several LLM calls (single call today; see Risks).

## Decisions
1. **Delta sections are ADDED**: OpenSpec rejects a MODIFIED section whose
   requirement is not in the base spec, so both deltas use
   `## ADDED Requirements` (`core-generation` and `cli-layer` capabilities).
2. **`RelacionPropuesta` is a frozen dataclass with plain `str` fields** in
   `core/generation/relations.py` (not Pydantic, no `Literal`): proposals come
   from the LLM and are filtered by `analizar_relaciones` against
   `TIPOS_RELACION` (imported from `schemas.relacion`); only surviving
   proposals ever reach a schema or a file.
3. **`min_confianza: float = 0.7` is a core parameter** validated in
   `[0.0, 1.0]` (else `ValueError`, before any LLM call); the CLI only forwards
   `--min-confianza`.
4. **Exactly one `llm.generar` call for the whole project**: the Spanish prompt
   lists `id: resumen` per document (frontmatter `resumen`, else the first 500
   words of the body) and asks for a JSON array with origen, destino, tipo (one
   of the seven canonical types), justificación (1-2 frases) and confianza
   (0.0-1.0). Zero documents → `[]` without calling the LLM (same courtesy as
   quote topic mode).
5. **JSON recovery reuses quote extraction's `_extraer_items`** (shared helper:
   code fences, prose, wrapper object, and a single object wrapped into a
   one-element array; the helper's generic single-object case was extended for
   this); nothing recoverable → `ValueError`, so a parse error never looks like
   "no proposals found".
6. **Silent discard set** (never crash on LLM noise): confianza below the
   threshold, non-numeric or outside [0,1]; tipo outside the canonical set;
   origen/destino not a project document id; origen == destino; a relation that
   already exists on the origin (same destino id + tipo, via `leer_relaciones`);
   the same (origen, destino, tipo) triple repeated within one answer (first
   wins).
7. **Deterministic order**: survivors sorted by (origen, destino, tipo).
8. **LLM/provider failures** are wrapped as
   `ValueError("Fallo al analizar relaciones: ...")` → red exit 2, the same
   pattern as `quotes` and `split`.
9. **`--output` always writes the file** (even `[]`), UTF-8, `ensure_ascii=false`,
   indent 2, fields origen/destino/tipo/justificacion/confianza, plus a green
   confirmation naming the file; the yellow
   `No se encontraron relaciones con confianza >= <umbral>` message is shown
   whenever the list is empty (with the default it renders exactly the
   mandated `... >= 0.7`).
10. **Table**: columns Origen, Destino, Tipo, Confianza (two decimals),
    Justificación.

## Risks
- **Context limit**: one call with every summary may overflow on very large
  projects; accepted for v1 (documented non-goal: chunking).
- **Plausible-but-wrong relations**: mitigated by the 0.7 threshold, the
  required justification and the fact that nothing is written — a human
  verifies before anything becomes a link.
