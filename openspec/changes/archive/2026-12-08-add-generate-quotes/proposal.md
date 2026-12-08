# add-generate-quotes

## Why
Curators need quotable passages from the knowledge base — either the key passages of one book or the relevant fragments about a topic across all documents — but LLM extraction can silently paraphrase or invent text. Without a verification step the artifact would not be trustworthy, and no command currently produces per-quote artifacts under `_meta/`.

## What Changes
- Add pure quote extraction to `core.generation.quotes`: the frozen `Cita` dataclass, `verificar_cita_textual` (literal matching after whitespace normalization), `extraer_citas_libro` (one LLM call over one document body) and `extraer_citas_tema` (search snippets then one LLM call), plus the pure `renderizar_citas` renderer (core-generation).
- Add `oc generate quotes <consulta>` to the CLI: automatic book/topic mode detection with `--book` and `--topic` overrides, `--output` for a custom path, writing a verified Markdown artifact under `_meta/citas/` (cli-layer).
