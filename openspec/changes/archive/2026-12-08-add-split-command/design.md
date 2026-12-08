# Design: add-split-command

## Context
`rutas_documentos` globs only `00_inbox/*.md` and `10_docs/*.md` (non-recursive), so a subfolder next to a document is invisible to `search`, `stats`, `validate` and every other command that indexes the knowledge base. `oc generate quotes` already solves the context-window problem for a single body with 10K/1K chunking, but chunk boundaries are arbitrary. A split command produces real chapter files with provenance, and quote extraction can consume them chapter by chapter while keeping the chunking fallback.

## Goals / Non-Goals
**Goals:**
- Cut a document into natural chapters with a pure heuristic (no LLM) or an LLM-assisted strategy.
- Record provenance (`libro_original`, `numero_capitulo`) in every chapter's frontmatter.
- Let `oc generate quotes` prefer chapters when they exist, falling back to the current chunking.
- Keep the CLI thin: no line scanning or slicing logic in `cli/main.py`.

**Non-Goals:**
- Merging, renumbering or editing existing chapter folders.
- Deleting or marking the original document after a split (the operation is additive).
- Indexing chapters in the global knowledge base (they stay in a subfolder on purpose: the original content must not be counted twice by `search`/`stats`).
- Chapter-aware `search`/`stats`/`validate` (they keep using the non-recursive glob).

## Decisions
1. **`PuntoDivision`** is a frozen dataclass in `core/generation/split.py`: `posicion` (character offset in the body) and `titulo_seccion`.
2. **Injected collaborators**: `detectar_secciones(cuerpo, estrategia, *, llm=None, patron=None)` and `dividir_en_capitulos(base, id_documento, estrategia, *, llm=None, patron=None, salida=None)` — the `llm`, `patron` and `salida` keyword-only parameters are the deviation from the sketch signatures, required by the pure-core mandate (same precedent as quotes).
3. **Heuristic strategy**: the body is scanned line by line (case-insensitive) with the default patterns `^Capítulo \d+`, `^## .+`, `^PARTE [\dIVXLCDM]+` (digits or Roman numerals, so `PARTE II` works); a custom `patron` REPLACES the defaults. The reported position is the character offset of the matching line's start. An invalid regex raises `ValueError` (exit 2 in the CLI).
4. **LLM strategy**: a candidate index is built with the patterns in force (custom pattern included). If non-empty, the index (position · line text, capped at 300 entries) is sent to the injected LLM, which must answer with a JSON array of positions to keep; unknown or non-numeric positions are ignored. If the index is empty, the first 5,000 characters are sent as numbered lines and the LLM answers with a JSON array of line numbers, which map back to offsets. LLM and JSON errors propagate to the caller (exit 2 in the CLI, never confused with "no sections").
5. **Chapter boundaries**: `dividir_en_capitulos` first strips the generated `# <titulo>` heading that `to_markdown` puts at the top of the body (so it never becomes a stray chapter), then uses the detected points as slice starts; when the first point is after position 0 a synthetic point `(0, titulo_documento)` is prepended so the preamble becomes chapter 1 (it is never discarded). A point with an empty slice is skipped. Each chapter body is written as one file regardless of size; the 10K/1K chunking stays inside `extraer_citas_libro`.
6. **Folder location**: by default `ruta.parent / id` (next to the original: `00_inbox/<id>/` or `10_docs/<id>/`), created with `exist_ok=True`; `--output <ruta>` overrides it and creates parent directories. Because the folder is a subfolder, the non-recursive glob keeps indexing only the original — no duplicated content in `search`/`stats`. Existing `cap-NN.md` files are overwritten; stale chapters from a previous, longer run are left in place (documented risk).
7. **Chapter metadata**: every chapter inherits the original frontmatter and overrides `id` (`<id>-cap-01`, zero-padded), `titulo` (`"<titulo> — <titulo_seccion>"`, or just the original title when they coincide), `fecha_modificacion` (now, UTC ISO-8601), `hash_cuerpo` (`None`, the body changed), `revision` (reset to the `borrador` defaults — a `verificado` state would require a hash of this new body) and the new `libro_original` / `numero_capitulo` fields. Files are written with `to_markdown(cuerpo)`.
8. **CLI `oc split <documento>`**: resolves the document by id or file stem (missing document or missing project → red error, exit 2). The heuristic path reads no `config.yaml`; only `--llm` loads the config and creates the LLM (missing config → exit 2; provider failure → red error, exit 2 via explicit wrapping). `--dry-run` prints one `· <posición> — <título>` line per point plus a summary and writes nothing (exit 0). Zero points → yellow `No se detectaron secciones en '<documento>'` and exit 0 without writing. Success → green `✓ N capítulos creados en <ruta>` naming the real folder.
9. **Quotes integration**: `extraer_citas_libro` resolves the document, then checks `ruta.parent / doc.id` for `.md` files. If at least one exists they are processed in `numero_capitulo` order (filename order as fallback), each chapter through the existing chunk loop and verified against that chapter's own body, with a global dedupe and the same 15-quote cap. With no folder (or an empty one) the current full-body chunking runs unchanged.
10. **`--llm` + `--pattern` combine**: the custom pattern builds the candidate index the LLM chooses from; both flags are accepted together.

## Risks / Trade-offs
- **Chapters are not indexed**: `search`, `stats` and `validate` ignore the folder by design (avoids double-counting); curators reach chapters only through `oc split` and `oc generate quotes`.
- **LLM positions can be wrong**: invalid or out-of-range positions are dropped silently; if the model returns nothing usable the result is "no sections" rather than a bad split.
- **Stale chapters**: re-running with fewer sections leaves old `cap-*.md` files behind; re-running with more overwrites the overlapping names.
- **A "chapter" may still be huge** (a 200K-character chapter): quote extraction keeps the per-chapter chunking for exactly this case.

## Alternatives Rejected
- Recursive glob for chapter folders: rejected — it would silently change `search`/`stats`/`validate` semantics and double-count every split book.
- Top-level `00_inbox/<id>-cap-NN.md` files: rejected — globally visible but duplicates the book's content in the index.
- LLM-only splitting: rejected — the heuristic must work with no config and no network.
- Sending the whole body (or just the first 5,000 chars) to the LLM: rejected — the first does not fit any local context, the second only finds divisions near the start.
