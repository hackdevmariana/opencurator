# add-criterion-document-type

## Why
OpenCurator must stay domain-agnostic: a curator also needs documents that do
not describe the world but how they want to work — preferences, obligations,
restrictions and exceptions. The `criterio` type is the external user's central
contribution and the proof that the tool imposes no domain: criteria are
authored by the human (no LLM), validated by the schema (the normative level is
mandatory) and queryable by agents through MCP before they act.

## What Changes
- documento-schema: `TipoDocumento` gains `criterio`; `DocumentoMetadata` gains
  the optional fields `nivel`, `ambito` and `fecha_decision` with a cross
  validator (a criterion MUST declare `nivel`; every other type MUST NOT set any
  of the three fields).
- core-generation: `renderizar_criterio` and `crear_criterio` structure a
  criterion as Markdown under `00_inbox/` without LLM or config;
  `listar_criterios` filters criteria by level.
- core-query: `listar_criterios` plus `criterios_totales` and
  `criterios_por_nivel` in `estadisticas`.
- cli-layer: `oc generate criterion` (deterministic scaffold) and the
  `Documentos` panel of `oc stats` always shows `Criterios: N` with a
  `Por nivel de criterio` table when N > 0.
- mcp-layer: the `list_criteria(nivel)` tool so an agent can read the curator's
  criteria before working.

## Capabilities

### New Capabilities
- None. Every affected capability already exists; this change adds or modifies
  requirements inside them.

### Modified Capabilities
- `documento-schema`: the `TipoDocumento` enum now includes `criterio`, and
  criteria carry `nivel`/`ambito`/`fecha_decision` with cross validation.
- `core-generation`: new pure scaffold functions for criteria.
- `core-query`: criterion listing and criteria counts in the statistics.
- `cli-layer`: new `generate criterion` command and criteria in the stats panel.
- `mcp-layer`: a seventh query tool, `list_criteria`.

## Impact
- `schemas/enums.py`, `schemas/documento.py`
- `core/generation/criterion.py` (new), `core/query.py`
- `cli/main.py`
- `mcp_server/server.py`
- Tests: `tests/schemas/test_documento_schema.py`,
  `tests/core/generation/test_criterion.py` (new),
  `tests/core/test_query.py`, `tests/cli/test_generate_criterion.py` (new),
  `tests/cli/test_stats.py`, `tests/mcp_server/test_server.py`.
- No new dependencies; the criterion scaffold uses no LLM and no `config.yaml`.
