# add-review-relations

## Why
`oc analyze-relations` proposes relations with a confianza score but nothing
turns them into verified links: the cycle "propose (LLM), validate (code),
curate (human)" ends with a JSON file nobody consumes. Curators need a guided
pass that accepts, parks or rejects each proposal and records who decided it.

## What Changes
- `añadir_relacion` gains traceability parameters `origen_relacion` and
  `estado_relacion` validated against the schema Literals, so the CLI can write
  relations with `origen_relacion="ia"` and the state the curator picks
  (core-query).
- New interactive command `oc review-relations [ruta]`: reads the proposals
  JSON (default `propuestas.json`), shows one Rich panel per proposal and
  offers `a`ccept / `p`ark as proposal / `r`eject / `s`alir, writing through
  `añadir_relacion` with no LLM and no `config.yaml` (cli-layer).
