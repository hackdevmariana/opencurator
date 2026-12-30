## Behavior Specification

### Recording rule (normative)

- The canonical candidate list is the normalized, deduplicated list produced by deterministic resolution parsing (the same list surfaced to the user and stored in resolution state).
- The canonical list is produced by the shared normalization used elsewhere in
  the project: `normalizar_autor` for authors and `slugificar` for works/concepts
  (from `core/names.py` / `schemas/documento`), the same functions used by
  `perfil_existe` and `clave_para_dedupe`. Scan/queue MUST NOT invent a third
  candidate-dedup normalization.
- **N > 1 (more than one canonical candidate):** the draft frontmatter MUST record `candidatos_propuestos` containing ALL N candidates, in canonical order, including the candidate the user selected (when interactive selection occurred). No candidate may be dropped at any layer between LLM-response parsing and frontmatter serialization.
- **N <= 1 (zero or one canonical candidate):** the draft frontmatter MUST record `candidatos_propuestos: []`.
- The rule applies only when a draft is written (interactive confirmation or a confident resolution that proceeds to drafting). It is independent of the parser's `ambigua` flag except insofar as ambiguity is how the interactive path is reached; a confident multi-candidate resolution (no prompt) also records all N.
- **Parked items (`necesita_clarificación`):** no draft is written and therefore no frontmatter exists. Candidate traceability in that state is the queue line's `candidatos:` metadata, which MUST list every proposed candidate. This preserves the base-spec invariant "no draft is written" for parked items.

### Layer boundary / diagnostic requirement

The reported reproduction shows a draft with a single candidate while the LLM proposed two and the user chose option 2. The current source serializes `list(resolucion.candidatos)` (full tuple). FASE 2 MUST begin with a diagnostic reproduction test:

1. **First, inspect the real artifact, not only a synthetic fixture.** Read
   `_meta/queue_drafts/murray-rothbard.md` from the user's test project and
   `git log -p core/queue.py` around its generation date. The observed prompt
   offered TWO candidates ("1. Charles Murray", "2. Murray Rothbard"), which
   proves `resolucion.candidatos` had N=2 at prompt time; therefore the loss
   occurred AFTER the prompt, in the interactive draft-construction path. The
   prime suspect is a filter that excludes the chosen candidate
   (e.g. `[c for c in candidatos if c != elegido]`), which would yield exactly
   `[Charles Murray]`. Inspect the interactive selection branch of
   `core/queue.py` for such a filter BEFORE writing the fixture.
2. Assert the written draft frontmatter `candidatos_propuestos` contains BOTH candidates and the entity is the chosen one.
3. Outcomes:
   - **Test passes on HEAD:** serialization is already correct for this path; document that the observed artifact likely came from a different version or a real LLM response whose parsed canonical list had N=1. The required code fix is then the N<=1 -> empty rule (and any other real deviation found).
   - **Test fails:** locate the layer dropping the candidate (parse/dedupe, confidence/ambiguity branch, interactive selection path, or frontmatter serialization) and fix it in deterministic post-LLM code only.

Allowed in FASE 2: changes to `_parsear_resolucion` or draft construction/serialization in `core/queue.py` when required by diagnosis. Not allowed: changes to `prompt_resolucion`, `prompt_borrador`, `_llamar_llm`, schema models, CLI behavior, or unrelated queue logic.

## Impact on existing tests

The N<=1 → `[]` rule changes observable behavior: a non-ambiguous resolution
with exactly one candidate previously recorded that single candidate in
`candidatos_propuestos` and will now record `[]`. Any existing test in
`add-queue-command` (e.g. `test_procesar_cola_ambiguedad_interactiva_usa_eleccion`
or single-candidate fixtures) that asserts the old behavior MUST be updated in
the same task (2.2), not left for task 2.9 to surface as a regression. This is
the same discipline applied to the `#` column in `add-queue-remove-clear`.

## Edge Cases

| # | Case | Expected |
|---|---|---|
| 1 | Single candidate returned (N=1, no ambiguity) | `candidatos_propuestos: []` |
| 2 | Zero candidates but a resolved entity (N=0) | `candidatos_propuestos: []` |
| 3 | N>1, interactive selection (user picks one) | frontmatter records ALL N, including the chosen one; draft entity = chosen |
| 4 | N>1, interactive skip (TTY, user skips) | item marked `necesita_clarificación`; queue line `candidatos:` lists ALL N; NO draft/frontmatter |
| 5 | N>1, `--no-input` / non-TTY (parked) | same as 4: queue line has ALL N, no draft |
| 6 | N>1, confident resolution (no prompt shown) | draft written for resolved entity; frontmatter records ALL N |
| 7 | Duplicate candidates in LLM output after normalization | dedupe preserves first appearance; N counted post-dedupe; recording follows the N>1/N<=1 rule |
| 8 | Existing draft collision / `ya_existe` profile | no draft written (existing base behavior unchanged); rule is irrelevant because no frontmatter is emitted |

## Test Plan

Core (`tests/core/test_queue_core.py`) — add/extend:
- `test_procesar_cola_ambiguedad_interactiva_registra_todos_los_candidatos`: N=2, selector picks option 2 -> draft frontmatter has `["Charles Murray", "Murray Rothbard"]` (or the fixture's two) and entity is chosen (diagnostic reproduction).
- `test_procesar_cola_candidato_unico_registra_lista_vacia`: N=1 non-ambiguous -> `candidatos_propuestos == []`.
- `test_procesar_cola_sin_candidatos_registra_lista_vacia`: N=0 with resolved entity -> `[]`.
- `test_procesar_cola_confianza_alta_multi_candidato_registra_todos`: alta + N=2, no prompt -> draft records both.
- `test_procesar_cola_ambiguedad_sin_input_marca_clarificacion` (extend): assert queue line keeps BOTH candidates and no draft file exists (already partially covered; make explicit).

CLI (`tests/cli/test_queue.py`) — add/extend:
- `test_process_apply_ambiguedad_tty_pide_seleccion` (extend): assert written draft frontmatter contains BOTH candidates and chosen entity.
- `test_process_apply_ambiguedad_no_input_marca_clarificacion` (extend): assert no draft written and queue line contains both candidates.

Schema (`tests/schemas/test_perfil_schema.py`): no change needed (field/default already covered).

## Resolved Decisions

- Edge case 3 maps to queue-line traceability, not frontmatter, because parked items write no draft (base spec). (User decision 1.)
- Delta framed as spec hardening + diagnostic-first fix, anchored to the observed reproduction. (User decision 2.)
- Recording rule keyed on canonical candidate count N>1 vs N<=1, not on the parser ambiguity flag. (User decision 3.)

## Open Questions

- Diagnostic outcome is unknown until FASE 2 reproduces the reported artifact path. The spec defines required behavior regardless of outcome; implementation may be test-only for the interactive path if it already complies, plus the N<=1 fix.
- If the reported artifact is available in the user's project, inspect it during FASE 2 to confirm whether it was produced by a pre-fix code path or by an LLM response whose parsed list had N=1. This does not block the spec.
