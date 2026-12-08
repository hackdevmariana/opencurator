# Design: filter-llm-works

## Context
`core/generation/profile.py` builds the `obras` section from two sources: `extraer_obras_de_metadatos` (deterministic, `origen: metadatos`) and the LLM answer (`origen: ia`). `combinar_obras` merges both by slug. `_es_titulo_valido` already protects the metadata path; the LLM path only deduplicates. `generar_secciones` currently receives `entidad` and `obras_metadatos` but not the parsed knowledge-base documents, and `cli/main.py` has them available as `parseados`.

## Goals / Non-Goals
**Goals:**
- Discard LLM works whose title is a generic container (`Título del documento`, etc.).
- Discard LLM works that the knowledge base attributes to a different author.
- Keep every discard silent: no warnings, no section failures, exit code unchanged.

**Non-Goals:**
- Re-validating metadata works (already filtered and author-scoped).
- Changing the prompts, the deduplication logic or the profile format.
- Searching inside `fuentes[].titulo` for the authorship check (only document titles, as specified).

## Decisions
1. **Single filter point.** Both filters live in `combinar_obras`, inside the loop that adds LLM works, immediately before the slug/dedup check.
2. **`_es_titulo_valido` always applies to LLM works.** It is independent of the knowledge base, so it runs even when no documents are supplied (backward compatible with existing callers and tests).
3. **`_verificar_autoria(entidad, titulo, documentos)`.** Compares `slugificar(titulo)` with `slugificar(doc.titulo)`:
   - matching document whose `autor` includes the entity (normalized with `normalizar_autor` and the existing token-subset `_coincide_autor`) → keep (`True`);
   - matching document with authors that do not include the entity → discard (`False`);
   - matching document without `autor` (or empty list) → keep (`True`), because authorship cannot be verified;
   - no matching document → keep (`True`), because the work may be real.
   Token-subset matching is required (not plain string equality): the entity "Mises" must match the recorded author "Ludwig von Mises".
4. **Optional threading.** `combinar_obras(obras_metadatos, obras_llm, entidad=None, documentos=None)` and `_aplicar_obras_metadatos(..., entidad=None, documentos=None)` keep their current call signature; `generar_secciones(..., documentos=None)` forwards the documents in both the normal and quick-mode paths. The authorship check runs only when both `entidad` and `documentos` are provided.
5. **Empty result after filtering.** `_aplicar_obras_metadatos` currently keeps the raw LLM list when the merged list is empty. When the section input was a list and every work is filtered out, the section is set to `SIN_OBRAS` instead, so filtered titles cannot survive through that branch.
6. **CLI wiring.** `oc generate profile` passes `documentos=[doc for doc, _ in parseados]` to `generar_secciones`.

## Risks / Trade-offs
- **Strict authorship discard.** A work that exists in the knowledge base under the wrong recorded author is discarded even if the LLM is right. This is accepted: the metadata is the source of truth and the user asked to filter false positives silently.
- **Title matching is exact after slugification.** Slightly different LLM titles (e.g. an appended `(¿autoría incierta?)`) do not match a metadata title and therefore pass; the prompt-level uncertainty note stays untouched.
- **`_es_titulo_valido` also rejects very short LLM titles (< 5 characters)**, consistent with the metadata path.

## Alternatives Rejected
- Filtering in the CLI: would duplicate core logic and leave the core API unprotected.
- Filtering inside `_seccion_desde_respuesta`: it has no access to the entity or the documents and also handles failures/placeholders.
- Discarding works for documents without `autor`: rejected by the user — unverifiable, keep.
