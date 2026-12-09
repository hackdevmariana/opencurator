# add-export-obsidian

## Why
OpenCurator's files are optimized for ingestion, stats and search, not for
browsing: relations live in frontmatter and there is no graph view. Obsidian
gives graph, backlinks and wiki links for free, but needs one file per
document with aliases and explicit `[[wiki]]` links. Curators want a read-only
navigable copy of the vault without touching the originals.

## What Changes
- New capability `core-export` with two pure functions:
  `renderizar_documento_obsidian` (frontmatter + aliases + body + optional
  `## Relaciones` section) and `exportar_obsidian` (walks the valid documents,
  resolves destination titles, writes `<salida>/<id>.md`, returns
  `(exportados, omitidos)`, optional `--clean` of orphans).
- New command `oc export obsidian [--output <ruta>] [--clean]` rendering the
  vault into `_export/obsidian` by default — outside `00_inbox/` and
  `10_docs/` so stats, search and validate never see it (cli-layer).
- No LLM, no `config.yaml`, deterministic and offline; originals are never
  modified (core-export).
