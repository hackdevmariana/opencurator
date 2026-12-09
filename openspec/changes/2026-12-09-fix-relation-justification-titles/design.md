# Design: fix-relation-justification-titles

## Context
`oc analyze-relations --candidates` prompts the LLM with `Documento A
({origen})` / `Documento B ({destino})`; small models often repeat those labels
in the `justificacion`. Titles are already validated metadata, so a deterministic
string rewrite fixes the readability problem with zero LLM involvement.

## Goals / Non-Goals
**Goals:**
- Readable justifications with real titles in candidate mode.
- Pure, deterministic post-processing — no prompt, model or CLI changes.

**Non-Goals:**
- Asking the LLM to use titles in the prompt (keeps prompts untouched).
- Rewriting whole-library-mode justifications.
- Any new command, flag or file format.

## Decisions
1. **Delta is MODIFIED** (`core-generation` only): the requirement
   "relation analysis MUST propose typed links between documents" already
   exists in the base spec — `add-analyze-relations-candidates` was archived in
   commit `7ffcbc2`, so the base text (lines 599-743) already carries the
   candidate mode and there is no archive-ordering dependency. The delta
   restates that requirement in full plus the new rewrite rule.
2. **Hook point**: in the candidate branch of `analizar_relaciones`, after
   `_extraer_items` recovers the answer and before `_construir` builds the
   record — the recovered element's `justificacion` is rewritten on a shallow
   copy of the element dict. A pure helper `_reemplazar_documentos(texto,
   titulo_a, titulo_b)` performs the substitution.
3. **Titles are resolved with `leer_metadatos(base, id).titulo`** and cached
   per document id (candidate pairs repeat documents, so this is at most two
   reads per unique document). Candidate ids were already validated before any
   LLM call, so resolution cannot raise `FileNotFoundError` here.
4. **Exact, case-sensitive, sequential substitution**: `str.replace("Documento
   A", titulo_origen)` then `str.replace("Documento B", titulo_destino)` — no
   regular expressions. Accepted edge case: an origin title that itself
   contained the literal "Documento B" would be touched by the second pass;
   titles are curated by the schema, so the risk is negligible and documented
   rather than defended against.
5. **Only `justificacion` is rewritten**: `origen`, `destino`, `tipo` and
   `confianza` are untouched; a non-string `justificacion` is left alone by the
   rewrite guard and discarded by `_construir` exactly as today. Titles are
   used verbatim (the CLI table already escapes Rich markup).
6. **Whole-library mode (`candidatos=None`) performs no rewrite**: that prompt
   never labels documents as `Documento A`/`Documento B` and a single answer
   covers many pairs, so there is no known origen/destino pair per answer to
   resolve titles from. Documented here as an explicit limitation.
7. **No CLI delta**: `cli-layer` describes the table columns and JSON fields,
   not the justification text, so the fix needs no `cli-layer` change.

## Risks
- **Variant spellings** ("documento A", "Documento A.") are not replaced —
  accepted: the mandate requires exact, case-sensitive matching.
- **Prompt drift**: if a future prompt change stops using the labels, the
  rewrite becomes a harmless no-op.
- **Cross-contamination** between a title and the other label — accepted per
  decision 4.
