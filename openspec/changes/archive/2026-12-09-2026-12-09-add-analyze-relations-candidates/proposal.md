# add-analyze-relations-candidates

## Why
`oc detect-candidates` produces cheap metadata pairs, but `oc analyze-relations`
still asks the LLM to review the whole library in a single call — which
overwhelms small local models (see the Qwen 2.5:7b note in the parser fix) and
wastes time on pairs nobody flagged. Scoring one known pair per call makes each
judgement focused and completes the two-step pipeline: detect cheaply,
classify expensively.

## What Changes
- Extend `analizar_relaciones` with `candidatos: list[ParCandidato] | None`
  (plus a `progreso` callback): `None` keeps today's single whole-library call;
  a list triggers one focused LLM call per candidate pair (core-generation).
- Add `--candidates` and `--candidates-file <ruta>` to `oc analyze-relations`,
  reading `_meta/candidates.json` and showing `Analizando candidato i/N...`
  progress (cli-layer).
