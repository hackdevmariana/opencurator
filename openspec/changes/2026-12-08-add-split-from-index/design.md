# Design: add-split-from-index

## Context
`markitdown` conversion flattens PDF structure: real bodies in `~/opencurator-test` keep chapter titles as plain lines (and often render the book's table of contents as dotted lines ending in page numbers), but never as `##` headings. The heuristic patterns and the LLM strategies of `add-split-command` both depend on that structure, so they silently detect nothing. The human curator can transcribe the index; the code should make the cuts deterministically.

## Goals / Non-Goals
**Goals:**
- A deterministic, LLM-free split driven by a human-provided index file.
- The same chapter files, provenance frontmatter and folder rules as the existing strategies.
- Keep the CLI thin: all searching/slicing lives in the pure core.

**Non-Goals:**
- Reading page numbers or offsets from the index (one title per line only).
- Auto-generating the index from the PDF.
- Reusing the index file across documents or caching it.
- Changing the heuristic or LLM strategies.

## Decisions
1. **Mutual exclusivity**: `--from-index` is incompatible with `--llm` and `--pattern`; combining them raises `ValueError` (red error, exit 2, message `--from-index no puede combinarse con --llm ni --pattern.`) BEFORE any document or index file is read. `--dry-run` and `--output` remain valid with `--from-index`. Only `--llm` may read `config.yaml`; `--from-index` never does.
2. **Index format**: UTF-8 plain text, one chapter title per line. Lines are trimmed; blank lines and lines whose trimmed form starts with `#` are comments and are ignored. A file that yields no usable title prints the yellow `El índice '<ruta>' no contiene ningún título.` and exits 0 without writing (missing/unreadable file → standard red error, exit 2).
3. **Normalization**: both the body and every title are normalized with `casefold` + diacritic removal (NFD, dropping combining marks, as `core.query._normalizar_con_mapa` does) and whitespace runs collapsed to a single space. The reported position is always the character offset of the match in the ORIGINAL body (the normalization carries a position map).
4. **Line-closing rule (TOC safety)**: for each title the FIRST occurrence whose match ends at the end of a physical line (only whitespace between the match and the line break) wins; TOC entries end with `......... 12` on the same line, so they are rejected and the real heading is chosen. When no occurrence of that title closes a line, the FIRST free occurrence is used as a fallback (documented risk: a TOC-only title then cuts inside the TOC — the curator refines the title).
5. **Order and duplicates**: titles are processed in index order, the result is sorted by ascending position, `titulo_seccion` carries the index line as written (trimmed) — never the body text — and a title repeated in the index yields a single point (the first line wins).
6. **Not-found handling is the caller's**: `detectar_secciones_desde_indices` returns only found points (empty list when nothing matches). The CLI derives the missing titles by comparing the index lines with the returned `titulo_seccion` values, prints the yellow `Aviso: no se encontró '<titulo>' en el cuerpo` per miss and, when nothing matched, the yellow `No se encontró ningún título del índice en '<documento>'` + exit 0 without writing. Warnings fire once because the CLI performs this check itself before delegating.
7. **Write path integration**: `dividir_en_capitulos` gains `titulos_indice: Optional[List[str]] = None`; when it is not None, detection goes through `detectar_secciones_desde_indices` and `estrategia`, `llm` and `patron` are NOT used for detection. Detection therefore runs twice (CLI check + writer) — accepted: it is pure, deterministic and costs microseconds; the alternative (passing precomputed points) would widen the writer's signature further.
8. **Preamble**: unchanged — when the first index title starts after position 0, the synthetic point `(0, titulo_documento)` makes the preamble the first chapter file (`cap-01`), exactly like the heuristic path.
9. **Function placement**: the new function is a sibling of `detectar_secciones` in `core/generation/split.py`; `detectar_secciones` itself is untouched, and the normalization helper stays local to `split.py` (no dependency on the private `core.query` helper).

## Risks / Trade-offs
- **A title that only exists in the TOC** (never closes a line in the body) falls back to the first free occurrence and cuts inside the TOC; mitigated by the curator refining the title — the yellow warning path only fires when the title is absent everywhere.
- **Titles spanning wrapped lines** match because whitespace (including newlines) collapses; a very generic title ("Introducción") could match an in-text mention first if it closes a line there.
- **Double detection** (CLI + writer) can theoretically diverge only if the file changes between calls — accepted.

## Alternatives Rejected
- Extending `detectar_secciones` with `estrategia="indice"`: rejected — the mandate is a standalone pure function and `detectar_secciones` keeps its two strategies.
- Index lines carrying page numbers or offsets: rejected — the format is one title per line, and offsets would couple the file to a specific PDF rendering.
- Last occurrence instead of first: rejected — end-of-book indexes and name indexes would win over the real headings.
- Asking an LLM to map index lines to positions: rejected — the whole point is a deterministic, config-free strategy.
- Passing precomputed `PuntoDivision` list into `dividir_en_capitulos`: rejected for now — a `titulos_indice` string list keeps the writer's contract declarative and re-runs the pure function.
