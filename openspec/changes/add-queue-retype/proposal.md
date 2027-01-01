## Summary

Add `oc queue retype <index> --tipo <nuevo_tipo>`: a thin, deterministic subcommand that changes the type (`autor` | `obra` | `concepto`) of an existing item in `_meta/queue.md` in place, preserving every other byte of the file and of the target line outside the type token. Items are often queued with the wrong type — `oc scan` defaults to `--tipo autor`, and verification against Wikidata can reveal that a `concepto` is actually a person — and today the only remedy is remove + re-add, which loses context and state.

## Motivation

Today there is no in-place way to correct a queue item's type. `oc queue remove` plus `oc queue add` loses `contexto`, the current state (`necesita_clarificación`, `error`, `procesado`, `ya_existe`) and traceability metadata (`borrador`, `candidatos`, `detalle`, `procesado`). `retype` is a local, deterministic edit of `_meta/queue.md` with the same contract as `remove`/`clear`: no `config.yaml`, no LLM, byte-stable untouched lines.

## Affected Files

Planning only (no code in this spec phase):

- `core/queue.py` — new pure mutation function (e.g. `cambiar_tipo`) + frozen result dataclass; reuses `_leer_estado_lineas`, `_indice_a_fila`, `clave_entidad`/`clave_para_dedupe`, `TIPOS_COLA`.
- `cli/main.py` — new `retype` subcommand under `queue_app` (Typer + Rich, `@_manejar_errores`, `_validar_proyecto_queue`).
- `tests/core/test_queue_core.py`, `tests/cli/test_queue.py` — test plan (see `design.md`).
- `docs/commands.md` — regenerated via `python scripts/generate_docs.py`.

Not affected: `mcp_server/` (it exposes no queue tools, verified), `pyproject.toml`, prompts/LLM, `schemas/`, `core/ingestion/`, `AGENTS.md` (its command map does not list queue subcommands), `_meta/queue_drafts/`, `_meta/perfiles/`.

## Edge Cases

| # | Case | Decision |
|---|---|---|
| 1 | State `procesado` | Allowed + yellow warning: the existing draft is not regenerated (meta `borrador:` preserved). |
| 2 | State `necesita_clarificación` | Allowed + yellow warning: state is kept and `process` will not re-evaluate until reset to `pendiente`. |
| 3 | State `error` | Same as 2 (keeps `detalle`). |
| 4 | State `ya_existe` | Allowed, no warning: there is no draft to regenerate and retype never touches `_meta/perfiles/`. |
| 5 | State `pendiente` | Allowed, no warning (happy path: retype then `process` with the new type). |
| 6 | `obra → autor` with `autor:` meta | **Mandatory** removal of the meta (the grammar rejects `autor` on non-`obra` items; otherwise the line becomes malformed and `queue list` fails exit 2) + yellow warning naming the removed value. |
| 7 | `autor → obra` | Only the type token changes; `obra` without `autor` meta is valid (the meta is optional). |
| 8 | Same type | Yellow `Aviso: el ítem ya es de tipo <tipo>.` + exit 0, **no write**. |
| 9 | Resulting active duplicate | Mirror `add` (D2): no write, yellow `Aviso: ya existe en la cola: <line>`, exit 0. |
| 10 | Multiple indices | Not supported (MVP): single index only. |
| 11 | Non-integer / out-of-range index / empty or missing queue file | Red + exit 2, no write. |
| 12 | Malformed queue line | Red error identifying the line + exit 2 (existing parser), no write. |
| 13 | Project not initialized | Red error suggesting `oc init` + exit 2. |
| 14 | No `config.yaml` / no LLM | `retype` never requires them. |
| 15 | Target line metas in non-canonical order | Minimal edit (type token only), not full re-serialization → metas preserved byte-identical. |

## Open Questions

Resolved decisions (spec-first discussion):

1. **Format**: OpenSpec change (FASE 1 mandatory per AGENTS.md) with the brief's 9 sections mapped to proposal/design/tasks/deltas.
2. **Active duplicate (D2)**: mirror `add` — no write, yellow, exit 0 (AGENTS invariant: duplicates = yellow, exit 0, never error).
3. **Stale state (D3)**: preserve state/metas + yellow warning that `process` will not re-evaluate until reset to `pendiente` (no auto-reset: would discard valuable diagnostic metadata `candidatos`/`detalle` and would violate "preserve all other metadata"; a future `oc queue reset <index>` can do it explicitly).
4. **Validation order**: project → `--tipo` → index → same-type → duplicate → mutation (deterministic multi-error precedence).
5. **Single index** (MVP, brief).
6. **Minimal in-place token edit**, not full re-serialization (preserves meta order/text byte-level).

No open questions remain.
