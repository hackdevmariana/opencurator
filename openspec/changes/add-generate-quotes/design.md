# Design: add-generate-quotes

## Context
`oc generate glossary` and `oc generate profile` already show the pattern: pure helpers in `core/generation/*` take an injected `LLMProvider`, the CLI loads `config.yaml`, creates the LLM and writes a Markdown artifact under `_meta/` with relative links. Quotes fit the same split: extraction and verification are pure, prompting/rendering stay out of the CLI, and the only side effects are the injected LLM call and the final file write.

## Goals / Non-Goals
**Goals:**
- Verified quotes only: every emitted quote must appear literally in the source body.
- One artifact per invocation under `_meta/citas/` (or a `--output` path).
- Automatic mode detection with explicit `--book` / `--topic` overrides.

**Non-Goals:**
- Re-rating, summarising or translating quotes (they are verbatim excerpts).
- Progressive/streaming extraction or multiple LLM rounds.
- A quote database across runs (each invocation is independent).

## Decisions
1. **`Cita`** is a frozen dataclass in `core/generation/quotes.py`: `texto`, `documento_id`, `documento_titulo`, `autor: str | None` (the document's first `autor`, else None).
2. **Injected LLM**: both extractors take `llm: LLMProvider` as the last parameter (deviation from the sketch signatures, required by the "pure core" mandate; same pattern as `generar_definiciones`).
3. **`verificar_cita_textual(cita, cuerpo)`** collapses every whitespace run (spaces, tabs, newlines) to a single space and trims both sides, then checks literal substring containment: case, accents and punctuation are compared as-is. A paraphrase or a case/accent-altered quote fails.
4. **Book mode, chunked**: `extraer_citas_libro(base, id_documento, llm)` resolves by exact id or file stem (`FileNotFoundError` when missing) and splits the body into ~10,000-character chunks with a 1,000-character overlap (bodies shorter than that stay a single chunk). It asks for each fragment's most important quotes as a JSON array of strings, collects every candidate, verifies each against the COMPLETE body, drops duplicates by normalized text and returns at most the first 15 verified quotes in discovery order. Each chunk gets up to `MAX_INTENTOS_EXTRACCION` (3) LLM calls, retrying only on parse errors or when the answer brings no candidate clearing the minimum length; a parseable answer that verifies nothing is accepted as empty for that chunk. **Accepted trade-off:** long books (e.g. ~870K characters) cost many more LLM calls than a single request, but no local model context can hold the whole book, so chunking is the only way to cover it completely. Unverified quotes are dropped silently; an empty list is a valid result.
5. **Topic mode**: `extraer_citas_tema(base, tema, llm)` runs `buscar_documentos(base, tema)`, takes at most the first 20 results, and makes up to `MAX_INTENTOS_EXTRACCION` (3) LLM calls asking for one long complete sentence (at least 20 words) per relevant snippet, as `{"texto", "documento_id"}` objects attributed to the listed ids, retrying only while no quote has verified or the answer cannot be parsed. Quotes attributed to unknown ids are ignored; each survivor is verified against its own document body (resolved with `leer_documento`); duplicates with the same normalized text are dropped. No search results → `[]` without calling the LLM. When the answer is a bare array of strings, or an object without `documento_id`, each quote is attributed to the FIRST search result whose normalized snippet contains it; quotes matching no snippet are dropped (accepted trade-off: a quote longer than the ±100-character snippet window cannot be attributed this way).
6. **LLM errors propagate** (JSON parse errors included, after the last retry): the CLI turns them into a red error and exit 2, never confused with "no quotes found" (exit 0).
7. **Mode detection** (CLI, using only public core helpers): exact slug match of the normalized consulta against each document's `titulo` slug or `id` wins; otherwise an accent/case-insensitive substring match of the consulta (≥3 normalized characters) against the title; first match in route order. `--book` forces this resolution and fails with exit 2 when nothing matches; `--topic` forces topic mode; combining both flags raises `ValueError` → exit 2.
8. **Artifact**: default `_meta/citas/<slug>.md` with `slug = slugificar(consulta)`; `--output <ruta>` overrides it (parent directories created). Frontmatter: `tema` (the consulta), `tipo: citas`, `fecha` (ISO-8601 UTC) and `documento_origen` (the book title) only in book mode; body: `# Citas: <consulta>`, a generated-at line, then each quote as a `>` blockquote with `— [titulo](relative/path) (id)` attribution and relative links computed from the artifact's directory.
9. **No file on zero results**: when nothing verifies, the CLI prints the yellow `No se encontraron citas verificables sobre '<consulta>'` and exits 0 without writing.
10. **No language/CJK filter**: unlike glossary definitions, quotes are verbatim excerpts, so literal verification already proves provenance; no language policy applies.
11. **Robust answer recovery**: `_extraer_items` accepts a pure JSON array, JSON inside a Markdown code fence, JSON surrounded by explanatory text, a single object with a `texto` key, an object wrapping the array (e.g. `{"citas": [...]}`) and a bare list of quoted strings (double or single quotes). Book candidates may be plain strings or objects with a `texto` key. When nothing can be recovered it raises `ValueError` carrying the first 200 characters of the answer, so a parse failure never looks like "no quotes found". Candidates are cleaned with `_limpiar_cita`, which collapses whitespace and strips leading/trailing ellipsis markers (`…`/`...`) copied from truncated search snippets, before the length filter and verification.
12. **Minimum quote length**: `MINIMO_PALABRAS_CITA = 15` and `MINIMO_CARACTERES_CITA = 80`; `cita_util(texto)` requires BOTH thresholds, and is applied in post-processing (in `_citas_de_cuerpo` and `extraer_citas_tema`) before `verificar_cita_textual`, so page references and leftover fragments never reach verification. `verificar_cita_textual` keeps its pure literal-equality semantics.

## Risks / Trade-offs
- **Long books need many calls**: a 870K-character book produces ~97 chunk calls at 10K per chunk; accepted because complete coverage is otherwise impossible with local LLM contexts, and each call is independent.
- **Models paraphrase**: strict literal verification can drop most or all quotes; the UX falls back to the "no verifiable quotes" message rather than shipping unverified text.
- **Substring detection can surprise** with short/generic consultas; mitigated by exact-first matching and the 3-character minimum.
- **Topic mode stays single-call**: search snippets are already short, so no chunking is needed there.
- **The threshold drops short epigrams**: legitimate but very short quotes (under 15 words or under 80 characters) are discarded; accepted because page references and leftovers poisoned the artifact, and verification cannot tell them apart.
- **Snippet attribution is bounded**: a string answer without ids can only be attributed when the quote fits inside the ±100-character snippet window; longer quotes survive only when the model returns `documento_id`.

## Alternatives Rejected
- Trusting the LLM output without verification: rejected — the whole point is hallucination-proof quotes.
- Splitting extraction into per-document batches: rejected for now; one call keeps cost and latency predictable.
- Rendering the artifact in the CLI: rejected — rendering belongs to the pure core, as with glossary and profile.
- Failing on any non-pure-JSON answer: rejected — local models routinely add prose or code fences, so the lenient recovery plus literal verification is safer than a hard failure.
- Measuring length in words OR characters only: rejected — characters alone keep long-but-empty fragments and words alone miss whitespace-padded junk; requiring both is stricter and predictable.
