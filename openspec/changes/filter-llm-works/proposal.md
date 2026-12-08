# filter-llm-works

## Why
Generated entity profiles can list works the entity did not write. Two leaks reach the `obras` section unchecked: the LLM returns container titles such as `Título del documento`, and it proposes books that merely cite the entity (for example Hoppe's `Monarquía, Democracia y Orden natural` inside a Mises profile because the source documents quote Hoppe). The metadata path already discards generic titles, but LLM works bypass that filter and are never checked against the authors recorded in the knowledge base. This change applies the existing title filter to LLM works and adds a cross-check against document authorship, discarding doubtful entries silently so profiles only show works attributable to the entity.

## What Changes
- Apply `_es_titulo_valido` to every LLM work before it enters the merged works list (generic container titles are discarded silently).
- Add `_verificar_autoria(entidad, titulo, documentos)` to discard LLM works whose matching knowledge-base document is authored by someone else.
- Thread the knowledge-base documents from `generar_secciones` down to the works merge, and pass them from `oc generate profile`.
- Keep the behavior backward compatible: without documents the authorship check is skipped and metadata works are unaffected.
