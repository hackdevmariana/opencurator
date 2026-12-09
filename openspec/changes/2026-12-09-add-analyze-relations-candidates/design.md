# Design: add-analyze-relations-candidates

## Context
`oc link` persists manual relations, `oc analyze-relations` proposes them with
one whole-library LLM call, `oc detect-candidates` now produces cheap metadata
pairs in `_meta/candidates.json`. This change joins the last two steps so the
LLM classifies only the pairs the metadata scan flagged.

## Goals / Non-Goals
**Goals:**
- One focused LLM call per candidate pair, with visible progress.
- Reuse every existing filter, prompt convention and JSON recovery path.

**Non-Goals:**
- Parallel or batched LLM calls, caching, resuming an interrupted run.
- Persisting proposals into documents (that stays `oc link` / a future apply
  step).
- Changing `oc detect-candidates` or its JSON format.
- Exposing candidates over MCP.

## Decisions
1. **Deltas are MODIFIED** (`core-generation`, `cli-layer`): both requirements
   already exist in the base specs (the parent change was archived), so the
   validator accepts MODIFIED and the delta restates each requirement in full
   with the new behaviour folded in.
2. **Signature**: `analizar_relaciones(base, llm, min_confianza=0.7,
   candidatos=None, progreso=None)`. The mandated `candidatos` parameter
   selects the mode; the optional `progreso: Callable[[int, int], None]`
   callback is how the CLI prints `Analizando candidato i/N...` without the
   core touching Rich (core keeps "no Rich/Typer dependency").
   *Alternative vetoed*: plain `print()` inside core.
3. **Pair prompt**: follows the mandated text verbatim — `Documento A
   ({origen})` / `Documento B ({destino})` with the same summary rule
   (frontmatter `resumen`, else the first 500 words), the candidate's `señales`
   rendered readably as one `clave: valor` line per signal (list values joined
   with `", "`), the seven canonical types, and `Devuelve JSON:
   {"tipo": ..., "justificacion": ..., "confianza": ...}` — plus the hardened
   rule "tipo DEBE ser exactamente una de las 7 palabras listadas" carried
   over from the earlier prompt fix.
4. **Response shape**: a single object with only `tipo`, `justificacion`,
   `confianza`; `origen`/`destino` ALWAYS come from the candidate (any ids in
   the answer are ignored). Recovery reuses `_extraer_items` (handles fences,
   prose, wrappers, single object). An answer of `[]` means "no relation for
   this candidate" and continues; an unrecoverable answer raises `ValueError`
   (never silently "no proposals").
5. **Validation order, before any LLM call**: `min_confianza` range → project
   exists (`FileNotFoundError` / `oc init`) → every candidate id exists in the
   project (`ValueError` naming the unknown ids, so a stale candidates file
   fails fast instead of burning N calls). An empty `candidatos` list returns
   `[]` with zero calls.
6. **Candidates file is read by the CLI**, not by core: the mandate scopes this
   change to two capabilities (core-generation + cli-layer), so the CLI parses
   the JSON into `ParCandidato` records and passes the list down. Malformed
   JSON → `ValueError` → exit 2.
7. **Flag semantics**: `--candidates` = default path `_meta/candidates.json`;
   `--candidates-file <ruta>` enables candidate mode by itself and wins when
   both flags are passed. Both combine freely with `--min-confianza` and
   `--output`.
8. **Empty candidates file** (`[]`): zero LLM calls, then the existing yellow
   `No se encontraron relaciones con confianza >= <umbral>` message, exit 0 —
   no new message, no file written unless `--output` says otherwise (existing
   rule: `--output` still writes `[]`).
9. **Ordering**: candidates are analysed in file order; the returned proposals
   are sorted by (origen, destino, tipo); the duplicate-triple guard (`vistos`)
   also spans candidate answers; the existing-relation guard via
   `leer_relaciones` applies per candidate.
10. **DEBUG print**: `print(f"DEBUG LLM RAW OUTPUT: ...")` in relations.py
    (from commit 4ebfb64) is removed in this change; with N candidates it
    would make output unusable.

## Risks
- **Cost scales linearly**: 302 candidates = 302 sequential LLM calls; the
  progress line makes that visible, concurrency is a non-goal for now.
- **Small local models** may still answer inconsistently per pair (already
  documented in the parser fix); per-pair prompts should actually help.
- **Stale candidates file** (documents renamed/deleted) fails fast with
  `ValueError` → exit 2 instead of producing wrong pairs.
