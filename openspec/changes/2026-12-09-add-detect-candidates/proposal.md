# add-detect-candidates

## Why
The curator needs a cheap, deterministic first pass over a project to spot
document pairs that look related before spending LLM time on
`oc analyze-relations` — or before hand-writing links with `oc link`. Pure
metadata comparison (shared authors, concepts, tags and direct citations) is
enough to surface obvious candidates and costs no model calls.

## What Changes
- Add the frozen `ParCandidato` dataclass and the pure function
  `detectar_candidatos(base)` to `core/query.py`: every unordered document
  pair scored by shared authors (normalized), shared concepts, shared tags and
  direct citation between titles; pairs with at least one signal are returned,
  ordered by (origen, destino) (core-query).
- Add the thin `oc detect-candidates [--output <ruta>]` command, which writes
  `_meta/candidates.json` (or the custom path) and never reads `config.yaml`
  or calls an LLM (cli-layer).
