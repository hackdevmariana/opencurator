# Design: add-criterion-document-type

## Context
Criteria are curator-authored normative documents: they constrain how the
curator (and any agent acting for them) works, not what the world is like. They
must be first-class in the schema (so validation enforces their structure),
visible in `oc stats`, listable from the CLI and queryable via MCP — all without
any LLM, because the content is the human's.

The change touches five existing capabilities. `documento-schema` grows the
`TipoDocumento` enum and the metadata contract; `core-generation` gains a pure
scaffold module; `core-query` gains a listing function and two statistics
fields; `cli-layer` gains a `generate criterion` command and a stats-panel
addition; `mcp-layer` grows from six to seven tools.

## Goals / Non-Goals

**Goals:**
- Schema-level guarantee: every criterion declares its normative level and no
  other document type can carry criterion fields.
- A deterministic scaffold (`generate criterion`) that only structures what the
  human wrote.
- Criteria visible in `oc stats` and reachable by agents via MCP.

**Non-Goals:**
- Editing, deleting or validating consistency between criteria (use `oc remove`
  or manual editing).
- LLM assistance for writing criteria (the criterion is the human's).
- Regenerating `_meta/` artifacts, scoring or weighting criteria.

## Decisions

1. **Five delta capabilities**: `documento-schema` (MODIFIED identity + ADDED
   criterion fields), `core-generation` (ADDED scaffold requirement — proposed
   beyond the original four so the pure functions are normative), `core-query`
   (MODIFIED umbrella), `cli-layer` (ADDED `generate criterion` + MODIFIED
   stats), `mcp-layer` (MODIFIED six → seven tools).
2. **Enum pinned in the spec**: no existing requirement lists `TipoDocumento`
   values, so the "identity fields" requirement gains the full value list
   including `criterio` — the enum becomes normative.
3. **`NIVELES_CRITERIO` constant** in `schemas/documento.py` feeding
   `Literal[*NIVELES_CRITERIO]` (the `TIPOS_RELACION` pattern) so schema, CLI
   error text and core share one source and can never drift.
4. **Criterion fields** live in a `# Criterion` block after `relaciones`:
   `nivel: Optional[Literal[...]] = None`, `ambito: Optional[str] = None`
   (empty/whitespace rejected when given), `fecha_decision: Optional[datetime] =
   None`. Cross validation is a new `model_validator(mode="after")`:
   `tipo == "criterio"` → `nivel` required (error naming the four values);
   `tipo != "criterio"` → all three must be `None`/absent (error listing which
   ones were set). `exclude_none` keeps existing documents' frontmatter
   byte-identical.
5. **`renderizar_criterio` builds a real `DocumentoMetadata`** (id from
   `generar_id(titulo)`, `tipo: criterio`, one synthetic `FuenteItem` with id
   `criterio-manual` and `tipo: manual`, `revision.estado` default `borrador`)
   and renders with `to_markdown`, so the frontmatter is valid by construction.
   One `now = datetime.now(timezone.utc)` feeds `fecha_creacion`,
   `fecha_modificacion` and `fecha_decision` (no file I/O; "pure" means no
   filesystem access). Body: `# <titulo>` + `## <Nivel>`
   (Preferencia/Obligación/Restricción/Excepción from a level-title map) with
   `descripcion` as first paragraph when given + `## Motivación` +
   `## Alternativas descartadas` (empty sections for the curator to fill).
6. **`crear_criterio` collision rule**: refuse when the resulting id matches any
   file stem under `00_inbox/`/`10_docs/` OR any stored document id (covers
   invalid-frontmatter files and same-id-different-filename documents);
   `ValueError` without writing. A missing project raises `FileNotFoundError`
   (`oc init`) via `rutas_documentos`. It writes only `00_inbox/<id>.md`.
7. **`estadisticas` counts criteria inside its existing `leer_metadatos` loop**
   (`if doc.tipo == "criterio"`), so `core/query.py` never imports
   `core.generation.criterion` (which imports `core.query` — a module cycle
   otherwise). `criterios_por_nivel` is ordered count descending then level
   ascending, mirroring `relaciones_por_tipo`.
8. **`listar_criterios` lives in `core/generation/criterion.py`** (per the
   mandate) while its requirement sits in the `core-query` delta (query
   semantics: it wraps `listar_documentos(base, tipo="criterio")` and reads each
   criterion's metadata for `nivel`/`ambito`).
9. **CLI flow**: validate `--nivel` against `NIVELES_CRITERIO` first (no I/O,
   red exit 2 listing the four values), then delegate to `crear_criterio`
   (project/duplicate errors flow through `_manejar_errores`). Success prints the
   green message `✓ Criterio '<id>' creado en <ruta>`. No `config.yaml`, no LLM:
   "generate" here means *scaffold an artifact deterministically*, the opposite
   of glossary/profile/quotes, because the criterion's content comes from the
   human.
10. **Stats panel**: the line `Criterios: N` is always shown after `Relaciones
    totales`, and the `Por nivel de criterio` table only when N > 0, rendered
    with the shared `_tabla_conteo` (which sorts keys ascending — the spec says
    "ordered by level ascending" to match the actual rendering).
11. **MCP `list_criteria(nivel=None)`**: a thin wrapper over `listar_criterios`
    returning one pipe line per criterion,
    `id | titulo | nivel | ambito | ruta_relativa` (`-` when `ambito` is
    `None`), `(sin criterios)` when empty and `Error: ` on failure — the same
    shape as `list_documents`. The existing tests asserting exactly six tools are
    updated to seven (they encode the spec count).

## Risks / Trade-offs

- **Archive conflict in core-query** → `add-remove-command` is already archived
  and its additions are part of the current base, so this change's core-query
  delta is generated from that base. If any other change modifies the same
  umbrella requirement before this one is archived, regenerate the delta first
  (tracked in tasks.md).
- **`oc generate` group help** still describes `_meta/` artifacts although
  `criterion` writes to `00_inbox/` → cosmetic; the group help is left unchanged
  to avoid touching shared assertions (documented in the command docstring).
- **Level titles are Spanish with accents** (`Obligación`, `Restricción`,
  `Excepción`) → a title map in `criterion.py`, keyed by the validated level, so
  it cannot miss.
