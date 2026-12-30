## Summary

Fix and harden `candidatos_propuestos` recording in `oc queue process --apply` so that draft frontmatter and parked-queue traceability faithfully preserve the full, canonical candidate list proposed by the LLM. The delta clarifies the existing `core-queue` ambiguity-resolution requirement, pins the behavior with tests, and makes the recording rule deterministic.

## Motivation

The base spec (`openspec/specs/core-queue/spec.md`, "process MUST resolve ambiguity explicitly and persist clarification state") requires that, when ambiguity was involved, "the proposed candidates MUST be recorded in the draft frontmatter as `candidatos_propuestos`". A real project artifact was observed where `_meta/queue_drafts/murray-rothbard.md` recorded `candidatos_propuestos: [Charles Murray]` even though the LLM proposed `[Charles Murray, Murray Rothbard]` and the user selected option 2 (Murray Rothbard).

In the current source (`core/queue.py`, line 838) the draft is built with `candidatos_propuestos=list(resolucion.candidatos)` and the parser only marks a resolution ambiguous when `len(candidatos) > 1`, so the interactive path should carry the full list. There is **no test coverage** for this scenario (only the schema test round-trips the field), so a regression or a layer-specific loss goes undetected. There is also a **confirmed deviation**: when a resolution is not ambiguous and only one (or zero) candidate exists, the current code records that single candidate in the frontmatter instead of an empty list, which is inconsistent with the "when ambiguity was involved" recording rule and with the edge case agreed for this fix.

This change is spec-first: it defines the required behavior and a diagnostic-first implementation plan. It does not change the LLM prompt, the LLM call, or any unrelated queue logic.

## Affected Files

Planning only (no code written in the spec phase):

- `core/queue.py` — recording rule at draft construction and/or deterministic post-parse handling, as determined by FASE 2 diagnosis.
- `tests/core/test_queue_core.py` — diagnostic reproduction and core behavior assertions.
- `tests/cli/test_queue.py` — CLI-mode assertions (interactive TTY frontmatter; `--no-input` queue-line traceability).

Not affected: `cli/main.py`, `schemas/perfil.py`, `mcp_server/`, `core/ingestion/converters.py`, `core/query.py`, prompts (`prompt_resolucion`, `prompt_borrador`), `_llamar_llm`.

## Open Questions

Resolved decisions (from the spec-first discussion):

1. **Parked items (`necesita_clarificación`) have no draft/frontmatter.** Traceability for parked items remains in the queue line's `candidatos:` metadata (already stored in full). The delta documents this explicitly: `candidatos_propuestos` frontmatter applies only when a draft is written. No parked draft is created.
2. **Observed reproduction vs. current source.** The reported artifact exists; the current source appears to serialize the full candidate tuple. FASE 2 must diagnose where the loss occurs (parse/dedupe, confidence path, selection path, or serialization) using a reproduction fixture; if the fixture passes on HEAD, the real deviation to fix is the N<=1 empty-list rule and the gap is test coverage.
3. **Recording rule.** Record the full canonical (normalized, deduplicated) candidate list whenever it contains MORE THAN ONE entry (`N>1`), including the chosen candidate when one was selected. Record an empty list when `N<=1`. This rule is independent of the parser's ambiguity flag and maximizes traceability (including the confident multi-candidate case). No change to LLM prompts or LLM logic.
