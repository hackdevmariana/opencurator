# add-split-command

## Why
Long books (hundreds of thousands of characters) are unwieldy as a single Markdown file: they are hard to navigate, they cannot be fed to any local LLM in one go, and quote extraction must already work around them with internal chunking. Curators need a first-class way to cut a document into natural chapters, keep the provenance of each chapter, and let downstream commands (starting with `oc generate quotes`) work chapter by chapter instead of guessing where to slice.

## What Changes
- Add pure splitting to `core.generation.split`: the frozen `PuntoDivision` record, `detectar_secciones(cuerpo, estrategia, ...)` (heuristic line patterns or LLM-chosen candidates) and `dividir_en_capitulos(base, id_documento, estrategia, ...)` which writes `cap-NN.md` files into a `<id>/` folder next to the original (core-generation).
- Add `libro_original` and `numero_capitulo` optional fields to `DocumentoMetadata` so chapter files record their provenance (documento-schema).
- Add `oc split <documento>` to the CLI with `--llm`, `--pattern`, `--dry-run` and `--output` (cli-layer).
- Make `extraer_citas_libro` prefer an existing chapter folder (one extraction pass per chapter) and keep the internal chunking as the fallback when no folder exists (core-generation).
