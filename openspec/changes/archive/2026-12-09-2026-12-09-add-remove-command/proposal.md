# add-remove-command

## Why
Deleting a document by hand leaves the graph broken: `relaciones[].destino`
and `basado_en[].documento_id` keep pointing at a file that no longer exists,
and nothing in the tool repairs that. Curators need a conscious delete that
refuses while references exist, or purges them in the same operation.

## What Changes
- core-query (MODIFIED): two pure functions — `referencias_entrantes` (typed
  incoming-reference report returned as frozen `ReferenciaEntrante` records)
  and `eliminar_documento` (deletes the file, optionally purges the incoming
  relations/dependencies and returns the frozen `ResumenBorrado`).
- cli-layer (ADDED): `oc remove <documento> [--cascade] [--yes]` with an
  interactive confirmation, exiting 2 with the reference counts while
  dangling links would be left behind unless `--cascade` is given.
- No LLM, no `config.yaml`; chapter folders and `_meta/*.json` are left
  untouched (non-goals).
