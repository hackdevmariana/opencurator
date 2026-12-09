# add-link-command

## Why
Documents in OpenCurator are isolated files: nothing records that one document
refutes, supports or cites another. Explicit typed links are the raw material of
the knowledge graph an agent will navigate, and the curator is the only
trustworthy source for them — `oc link` must make creating a link as cheap as
writing a note.

## What Changes
- Replace `RelacionMetadata` with the `Relacion` model (destino, canonical `tipo`,
  optional `nota` plus traceability fields `origen`/`estado`/`justificacion`) and keep
  `DocumentoMetadata.relaciones` typed with it (relacion-schema, documento-schema).
- Add the pure functions `añadir_relacion` (resolves both ends, rejects unknown
  types, self-links and duplicates, rewrites only the origin frontmatter) and
  `leer_relaciones`, plus `relaciones_totales` and `relaciones_por_tipo` in
  `estadisticas` (core-query).
- Add the thin `oc link <origen> <destino> --tipo <tipo> [--nota <texto>]` command
  and render the relation totals in `oc stats` (cli-layer).
