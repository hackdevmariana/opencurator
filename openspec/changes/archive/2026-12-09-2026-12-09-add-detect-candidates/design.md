# Design: add-detect-candidates

## Context
`oc link` persists explicit relations, `oc analyze-relations` proposes them
with an LLM. Nothing cheap sits between them: a metadata-only scan that tells
the curator where to look first. All required metadata (autor, conceptos,
tags, fuentes) already lives in `DocumentoMetadata`; `normalizar_autor` and
`slugificar` already exist.

## Goals / Non-Goals
**Goals:**
- One pure core function, deterministic output, zero I/O beyond reading.
- A JSON artifact (`_meta/candidates.json`) that a human or a future command
  can consume.

**Non-Goals:**
- Any LLM scoring or explanation (that is `oc analyze-relations`).
- Turning candidates into relations (a future apply/review flow).
- Reading candidates back or exposing them over MCP.
- Fuzzy/tf-idf similarity, co-citation networks, graph traversal.

## Decisions
1. **Delta sections are ADDED** (`core-query` and `cli-layer`): OpenSpec
   rejects MODIFIED sections whose requirement is not in the base spec.
2. **Unordered pairs, origin = first in id order**: pairs are enumerated once
   (i < j over `listar_documentos`, which is ordered by id) so `origen` is the
   earlier document; the result is then `sorted()` by (origen, destino) as the
   spec requires (both steps give the same order; the sort makes it explicit).
3. **Only non-empty signals appear in `señales`**, with the fixed key order
   `autor_compartido`, `conceptos_compartidos`, `tags_compartidos`,
   `cita_directa` — the mandated JSON example omits `tags_compartidos` for
   this reason.
4. **`autor_compartido`**: authors of both documents matched after
   `normalizar_autor` (so "Ludwig von Mises" and "Ludwig Mises" match); the
   list preserves the origin's order and renders the origin's original
   spelling.
5. **`conceptos_compartidos` / `tags_compartidos`**: exact-string
   intersections preserving the origin's order (same exactness the stats
   tables already use).
6. **`cita_directa`**: `"<origen> cita a <destino>"` when any `fuentes[].titulo`
   of the origin slugifies (`slugificar`) to the destination's title slug,
   else `"<destino> cita a <origen>"` when the reverse holds; when both hold
   the origin direction wins (deterministic). Absent otherwise. Chosen over
   matching `archivo_original` (titles are the human-facing citation).
7. **`ParCandidato.señales` is a plain `dict[str, Any]`** inside a frozen
   dataclass (frozen blocks rebinding, the dict stays a value); the CLI
   serializes with `dataclasses.asdict`.
8. **CLI writes JSON with `ensure_ascii=False`, indent 2** (the `señales` key
   keeps its `ñ`, as in the mandated example) after creating the parent
   directory — the repo's existing write pattern. Green
   `✓ N candidatos detectados y guardados en <ruta>`; zero candidates →
   yellow `No se encontraron candidatos`, exit 0, **no file written or
   touched** (a stale file from a previous run stays untouched).
9. **No `config.yaml`, no LLM**: the command never calls `load_config` or
   `crear_llm`; a missing project fails with the red `oc init` error (exit 2)
   via `listar_documentos`.

## Risks
- **Slug collisions** could mark a false citation (two different titles
  slugifying alike); accepted — the output is advisory, nothing is persisted
  into relations.
- **Exact tag/concept matching** misses case or accent variants; consistent
  with how `oc stats` counts them today.
- **O(n²) pairs**: fine for projects of dozens of documents; revisit if a
  project reaches thousands.
