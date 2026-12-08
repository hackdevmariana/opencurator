# add-review-works

## Why
Authorship recorded in frontmatter is only as good as the ingestion that wrote it: documents can carry a wrong author, a variant spelling, or no `autor` at all, and nothing in the CLI lets a human inspect and repair that. Today the only automated protection is `oc generate profile`'s LLM-side filtering, which discards doubtful works but never fixes the metadata they came from. `oc review-works` gives curators a read-only inventory of works per author and an interactive pass that assigns authors to unattributed documents and corrects misattributed ones, keeping every write limited to the document's own frontmatter.

## What Changes
- Add the pure `ObraResumen` dataclass and `listar_obras_por_autor(base)` to `core.query`: works grouped by normalized author, unattributed works under `desconocido`, deterministic ordering (core-query).
- Add `oc review-works` to the CLI: no-argument listing, `--author` filter (accent-insensitive), `--unknown-only`, `--dry-run`, `--export-csv`, and an interactive per-author menu that assigns an author to unattributed works or corrects a registered one by rewriting the document frontmatter (cli-layer).
