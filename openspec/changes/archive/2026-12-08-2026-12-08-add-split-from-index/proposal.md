# add-split-from-index

## Why
PDF extraction with markitdown flattens the heading hierarchy: chapter titles survive as plain text lines but never as `##` headings, so neither the `^Capítulo \d+` / `^## .+` heuristics nor the LLM strategies can find them. The curator already knows each book's index; they should be able to hand the chapter titles to `oc split` and get deterministic cuts with no model in the loop.

## What Changes
- Add the pure function `detectar_secciones_desde_indices(cuerpo, titulos) -> list[PuntoDivision]` to `core.generation.split`: normalized title search (lowercase, accent-stripped, whitespace-collapsed), first match that closes a line with a free-match fallback, points sorted by position (core-generation).
- Add `--from-index <ruta>` to `oc split`: reads one chapter title per line (blank lines and `#` comments ignored), warns yellow per title absent from the body, aborts yellow/exit 0 when none matches, never reads `config.yaml` or calls an LLM, and is mutually exclusive with `--llm` and `--pattern` (ValueError → exit 2) (cli-layer).
