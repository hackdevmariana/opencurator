# add-analyze-relations

## Why
`oc link` makes manual typed links cheap, but a project with dozens of documents
still requires the curator to spot every refutation, support or citation by hand.
The knowledge graph needs a first draft of candidate relations that the curator
can verify afterwards — the automatic counterpart of `oc link`, feeding the
`origen="ia"` / `estado="propuesto"` flow designed in add-link-command.

## What Changes
- Add `core/generation/relations.py` with the frozen `RelacionPropuesta` model
  and the pure function `analizar_relaciones(base, llm, min_confianza=0.7)`:
  one LLM call with every document summary, then filters by threshold, canonical
  type, document existence, self-proposal and duplicates (core-generation).
- Add the thin `oc analyze-relations [--min-confianza <float>] [--output <ruta>]`
  command: Rich table by default, JSON file with `--output`, never writes
  documents (cli-layer).
