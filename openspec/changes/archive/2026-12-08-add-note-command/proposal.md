# add-note-command

## Why
Researchers curating documents need a lightweight way to record annotations while they work: a short remark attached to a document, persisted with it and discoverable later. Today OpenCurator has no supported mechanism for this — notes live in separate ad-hoc files or in the researcher's head, get lost between sessions, and are invisible to `oc search` and `oc stats`. Adding an `oc note` command backed by a `Nota` schema keeps the curation workflow inside the CLI: notes are stored in each document's frontmatter (portable with the file), searchable alongside title and body, and counted in the stats panel.

## What Changes
- Add a `Nota` model (`fecha`, `contenido`) and a `notas: list[Nota]` field to `DocumentoMetadata` (documento-schema).
- Add `añadir_nota(base, id_o_nombre, contenido)` and `leer_notas(base, id_o_nombre)` to `core.query` (core-query).
- Make `buscar_documentos` with `campo="texto"` also match note contents (core-query).
- Add `notas_totales` to `Estadisticas` (core-query).
- Add `oc note <documento> [<contenido>] [--file <ruta>]` with interactive prompts, confirmation message and exit codes (cli-layer).
- Show `Notas totales` in the `Documentos` panel of `oc stats` (cli-layer).
