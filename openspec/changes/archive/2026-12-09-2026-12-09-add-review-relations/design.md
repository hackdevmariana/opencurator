# Design: add-review-relations

## Context
`oc analyze-relations --output` writes a JSON array of proposals
(`origen`, `destino`, `tipo`, `justificacion`, `confianza`) that nothing reads.
`Relacion` already carries traceability fields (`origen`, `estado`) but
`añadir_relacion` hardcodes `manual`/`verificado`, so an AI-originated link is
indistinguishable from a hand-made one. This change closes the curation loop.

## Goals / Non-Goals
**Goals:**
- A human decision per proposal with full traceability (who proposed, who
  decided, in what state).
- Zero LLM/config dependency: review is deterministic and offline.

**Non-Goals:**
- Batch modes, filters or a `--yes` non-interactive path.
- Editing or deleting proposals, or reviewing relations already persisted.
- Changing `Relacion`, `añadir_relacion`'s existing validation order, or any
  other command.

## Decisions
1. **Two deltas**: MODIFIED `core-query` (the requirement "core MUST provide
   pure query functions over a project base" exists at spec lines 6-242 and is
   restated in full — text lines 6-95 plus its 34 scenarios copied verbatim,
   plus the patched `añadir_relacion` paragraph and two new scenarios) and
   ADDED `cli-layer` (no `review-relations` requirement exists yet).
2. **Traceability validation runs first**: `origen_relacion` outside
   `("manual", "ia", "importado")` or `estado_relacion` outside
   `("propuesto", "verificado", "descartado")` → `ValueError` listing the
   allowed values, before any other check and before any write. The relative
   order of the pre-existing checks (tipo → destino → origen → self-link →
   duplicate) is untouched, so existing behaviour and tests are preserved.
   Rationale: invalid traceability must never reach a write, and putting it
   first avoids changing any pairwise precedence among the old checks.
3. **Defaults keep current behaviour**: `origen_relacion="manual"`,
   `estado_relacion="verificado"` — every existing caller (`oc link`, tests)
   writes byte-identical frontmatter as before.
4. **Duplicate handling delegates to the core**: after `a` or `p`,
   `añadir_relacion` returning `False` means the identical relation (same
   destino id + tipo) already exists on the origin → yellow warning naming the
   pair, counted as `ya existente`, never as accepted/persisted, and the run
   continues. Checking up-front in the CLI would duplicate core logic; the
   mandate's "sin fallar" phrasing matches the `False` return path.
5. **Read-time validation is structural only**: the file must be UTF-8 JSON, a
   top-level array, and every element an object with the string keys `origen`,
   `destino`, `tipo`, `justificacion` and a numeric `confianza`; otherwise red
   error naming the path and exit 2. Semantic errors (invalid `tipo`, unknown
   document, self-link) surface from `añadir_relacion` when the curator chooses
   to write, as the usual red error with exit 2 — keeps the command thin and
   avoids rejecting a file the curator might only want to reject entries from.
6. **Project check first**: the command verifies the project (usual `oc init`
   `FileNotFoundError`) before touching the JSON, so an uninitialized project
   always yields the `oc init` message with exit 2 regardless of the file.
7. **Panel and menu**: one Rich panel per proposal titled with its position
   (`Propuesta i/N`), showing `origen → destino`, `tipo`, `confianza` with two
   decimals and the full `justificacion`; then `Prompt.ask` restricted to
   `a`/`p`/`r`/`s` (the `review-works` menu pattern; invalid input re-prompts).
   `a` writes `estado_relacion="verificado"`, `p` writes `"propuesto"`, both
   with `nota=justificacion` and `origen_relacion="ia"`; `r` writes nothing;
   `s` ends the traversal keeping prior decisions.
8. **Summary**: after the last proposal or on `s`, the green line
   `✓ N aceptadas, M guardadas como propuesta, K rechazadas, J ya existentes`
   (labels always plural, as mandated) and exit 0. An empty array prints only
   the yellow `No hay propuestas que revisar` and exits 0 with no summary.
9. **No CLI-layer exit-code delta**: the existing "commands MUST use
   documented exit codes" requirement already covers 0/2 for this flow.

## Risks
- **Mid-run data errors**: accepting a proposal whose document id is unknown
  aborts with exit 2 and no summary — accepted (decision 5); the curator fixes
  the JSON and reruns; already-written relations stay written.
- **Very long justifications** make tall panels — accepted, Rich scrolls.
- **Duplicate + `s` interplay**: a proposal counted as `ya existente` is not
  re-asked — accepted, it cannot be written anyway.
