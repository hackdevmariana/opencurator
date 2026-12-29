# Design: add-queue-command

## Placement

- `schemas/perfil.py` (new): Pydantic models for draft profile frontmatter.
  `extra="forbid"`, Literal/validator constraints. Pure schema, no I/O.
- `core/queue.py` (new): pure parsing/serialization/state logic and the
  process-add-list operations. I/O only in the explicit queue/draft read-write
  functions (same pattern as other core modules). No Rich, no Typer, no LLM
  client construction; the LLM is an injected callable so tests mock it.
- `cli/main.py`: `queue` Typer subgroup with `add`, `list`, `process`.
  Thin adapter: parse args, load config only when `process --apply` needs the
  LLM, delegate to core, render Rich. `_manejar_errores` wraps execution
  errors to exit 2.
- `tests/core/test_queue.py`, `tests/cli/test_queue.py`.

No changes to `core/generation/profile.py`, `core/generation/profile_merger.py`,
`core/generation/enrichment.py`, `core/names.py`, `core/query.py`, or
`core/ingestion/converters.py`.

## Queue file format (canonical)

`_meta/queue.md` is a flat UTF-8 Markdown checklist. Blank lines and `#` comment
lines are ignored. Every other line MUST match the item grammar; a non-matching
line is a parse error (`ValueError`) and the CLI reports it as exit 2 naming the
line number and content.

Grammar (one item per line):

```text
item      := "- [" mark "] [" tipo "] " entidad metas?
mark      := " " | "x"
tipo      := "autor" | "obra" | "concepto"
entidad   := text without " — " and without "]" (trimmed, non-empty)
metas     := " — " meta (" · " meta)*
meta      := key ": " value
key       := "contexto" | "autor" | "estado" | "procesado" | "borrador" | "candidatos" | "detalle"
```

Parsing rules (deterministic):
- Split the entity at the first ` — ` (space, em dash, space). The entity MUST
  NOT contain ` — `.
- Parse metas by scanning for recognized ` · <key>: ` boundaries (keys above).
  The value of a meta runs until the next recognized key boundary or end of line.
  This makes `contexto` and `detalle` safe for normal punctuation except the
  literal boundary ` · <known-key>: `.
- `candidatos` is a comma+space separated list (`A, B, C`); candidate names
  MUST NOT contain ` · ` or `, ` sequences that would break parsing.
- Unknown keys, missing `[`/`]`, unknown `tipo`, or malformed dates are parse
  errors.

Canonical serialization (what `add` and `process` write):
- pending: `- [ ] [autor] Charles Murray`
- pending + context: `- [ ] [autor] Murray — contexto: el de La anatomía del Estado`
- obra with author: `- [ ] [obra] El apogeo del capitalismo — autor: Werner Sombart`
- clarification: `- [ ] [autor] Murray — contexto: ... · estado: necesita_clarificación · candidatos: Charles Murray, Murray Rothbard`
- processed: `- [x] [autor] Charles Murray — procesado: 2026-12-25 · borrador: _meta/queue_drafts/charles-murray.md`
- ya_existe: `- [x] [autor] Charles Murray — estado: ya_existe · procesado: 2026-12-25`
- error: `- [ ] [concepto] intervencionismo — estado: error · detalle: JSON de LLM irrecuperable`

The checkbox carries the terminal/open distinction (`[x]` terminal for
`procesado`/`ya_existe`; `[ ]` open for `pendiente`/`necesita_clarificación`/`error`).
The `estado:` meta disambiguates the non-pending open states and `ya_existe`.
A plain `[ ]` line with no `estado:` meta is `pendiente`; a plain `[x]` line
with `procesado:` and no `estado:` is `procesado`.

## States

Exactly five: `pendiente`, `procesado`, `necesita_clarificación`, `ya_existe`,
`error`.

- `ya_existe` is a curation-integrity outcome: the profile already exists in the
  main wiki, so no draft is regenerated and the LLM is NOT called.
- `necesita_clarificación` and `error` are non-fatal, persisted outcomes; they
  keep the item visible for human curation.
- `process --apply` only acts on `pendiente`. `error` is never retried blindly;
  the user resets it by editing the line back to a plain pending item. Automatic
  `--retry-errors` is out of scope.

## Profile draft schema (`schemas/perfil.py`)

```python
class ObraDraft(BaseModel):
    model_config = {"extra": "forbid"}
    titulo: str
    origen: Literal["ia"]

class PerfilDraft(BaseModel):
    model_config = {"extra": "forbid"}
    entidad: str
    tipo: Literal["autor", "obra", "concepto"]
    estado: Literal["pendiente_revision"]
    generado: datetime          # UTC ISO 8601
    origen: Literal["queue"]
    obras: list[ObraDraft] = []
    variantes: list[str] = []
    autor: str | None = None    # only meaningful for tipo obra
    candidatos_propuestos: list[str] = []
    contexto: str | None = None
```

Validation rules:
- `extra="forbid"`.
- `entidad` non-empty after strip.
- `autor` MAY be set only when `tipo == "obra"` (validator); otherwise `None`.
- `candidatos_propuestos` records ambiguity candidates when clarification was
  needed/resolved; empty list otherwise.

The model validates the frontmatter **before** the draft file is written. A
validation failure is treated as an item error (raw saved to `errors/`).

## Compliance (configurable via config.yaml)

Draft profiles generated by `oc queue process` MUST include an HTML comment at
the top of the body unless suppressed with `--no-compliance`. The content of this
comment depends on the `compliance.framework` setting in `config.yaml`:

- `"none"` (default): generic notice:
  ```html
  <!--
    Contenido generado por IA para exploración preliminar.
    Verificar contra fuentes originales antes de citar o utilizar.
    Estado: pendiente_revision
  -->
  ```
- `"fjhsb"`: FJHSB-specific notice citing directriz 2:
  ```html
  <!--
    BORRADOR GENERADO POR IA PARA EXPLORACIÓN PRELIMINAR.
    Según las Directrices FJHSB: "Los resúmenes generados mediante IA solo
    podrán utilizarse para la exploración bibliográfica preliminar, nunca
    como sustituto de la lectura e interpretación de las fuentes originales."
    Estado: pendiente_revision
  -->
  ```
- `"custom"`: user-provided text from `compliance.custom_notice` in `config.yaml`.

If `config.yaml` is missing or `compliance` is not set, default to `"none"`.
For `process --apply`, a missing `config.yaml` still exits 2 before drafting
(existing requirement); the default applies when config exists without a
`compliance` section.

Validation rules (FASE 2, `cli/config.py`): `AppConfig` currently uses
`extra="forbid"`, so it MUST gain an optional `compliance` section modeled as a
Pydantic object (`framework` literal `none|fjhsb|custom`, `custom_notice` optional
string). An invalid `framework` value, or `custom` with a missing/empty
`custom_notice`, is a config validation error (exit 2). `custom_notice` MUST NOT
contain the HTML comment terminator `-->`. `oc setup` does not write `compliance`
(the default `none` is the normal case).

The `--no-compliance` flag suppresses the notice entirely (explicit opt-out).

## Draft body

The body mirrors the final profile sections so `enrich-profiles` can operate
later, plus a compliance HTML comment at the top (content determined by
`compliance.framework` in `config.yaml`, as described in the Compliance section).

```markdown
<!-- (compliance HTML comment per config; omitted with --no-compliance) -->

## Resumen
...

## Ideas clave / Contribuciones
...

## Obras mencionadas
...

## Referencias

_(pendiente de oc enrich-profiles)_
```

The comment is a compliance notice rendered from the configured framework; it is
part of the generated body, not frontmatter.

## Existing-profile detection (reuse, no new logic)

A profile "already exists" when either:
- `_meta/perfiles/<slug>.md` exists for `slugificar(entidad_resuelta)`, OR
- for `tipo == "autor"`, the normalized form of the entity matches the
  normalized `entidad` or any `variante` of an existing profile, using the
  shared `normalizar_autor` from `core/names.py` (the same function used by
  merge-profiles / enrichment / profile generation).

For `obra` and `concepto`, slug equality is the primary check (variant matching
applies only where author-name normalization is meaningful). The check reads
profiles via the existing `_leer_perfil`/normalization path; it does not invent
a second normalization.

## Add semantics

- `oc queue add "X" --tipo autor|obra|concepto [--contexto TEXT] [--autor AUTOR]`
- `--tipo` defaults to `autor`. Invalid type → exit 2 listing allowed values.
- `--autor` is only valid for `--tipo obra`; otherwise exit 2.
- Duplicate detection: same `tipo` + normalized entity key (casefolded
  `normalizar_autor`/slug key consistent with detection) already present with
  state `pendiente` or `necesita_clarificación` → yellow warning, no new line,
  exit 0. If present only as `procesado`/`ya_existe`/`error` → append a new
  pending item (re-queue is intentional).
- `add` creates `_meta/queue.md` (and `_meta/`) if missing, with a leading
  `# Cola de intenciones` comment line. It never rewrites existing item lines.

## List semantics

- Reads `_meta/queue.md`, renders a Rich table: tipo, entidad, estado, contexto,
  resultado (borrador path / candidatos / detalle). No LLM, no writes, no config.
- Missing/empty queue → yellow "No hay items en la cola." exit 0.
- Parse error → exit 2.

## Process semantics

- Default (no `--apply`): dry-run. No LLM, no config, no writes. Lists pending
  items that would be processed. If any pending → exit 1 (mirrors triage). If
  none → yellow "No hay items pendientes." exit 0.
- `--apply`: requires initialized project and valid `config.yaml` (LLM). Loads
  config once; fails with exit 2 suggesting `oc setup` if missing.
- Processes items in file order, but only those in state `pendiente`.
- For each pending item:
  1. **Existence check** (no LLM): if already exists in `_meta/perfiles/` →
     mark `ya_existe` (with `procesado:` date), append nothing to drafts, no LLM.
  2. **Draft collision** (no LLM): if target draft path already exists →
     yellow warning, mark `procesado` pointing to the existing draft, no overwrite.
  3. **Resolution (LLM, phase 1)**: ask model for a strict JSON resolution
     `{ "entidad_resuelta": str, "candidatos": [str], "confianza": "alta"|"media"|"baja" }`.
     If context is present, include it in the prompt. Resolution is "ambiguous"
     when the model returns >1 plausible candidates and cannot pick one with
     confidence given the context.
  4. **Ambiguity handling**: if ambiguous and interactive (stdin is a TTY and
     not `--no-input`) → prompt the curator to pick a candidate or skip; chosen
     candidate becomes `entidad_resuelta` and is recorded in `candidatos_propuestos`.
     If ambiguous and non-interactive → set state `necesita_clarificación`, store
     `candidatos: ...` in the queue line, continue.
  5. **Drafting (LLM, phase 2, only when resolved)**: prompt for a strict JSON
     draft `{ "resumen": str, "ideas_clave": [str], "obras": [{"titulo": str}], "variantes": [str] }`.
     Uses general knowledge (explicitly stated in prompt) — this differs from
     `generate profile`, which forbids invention; the draft is marked
     `origen: queue` / `estado: pendiente_revision` and carries the compliance
     notice configured for the run (or none with `--no-compliance`).
  6. **Validate & write**: build `PerfilDraft` + body, validate with Pydantic,
     write atomically-safe (write file, never overwrite existing). On success mark
     `procesado` with draft path.
- **Item failure (content)**: JSON unparseable/unrecoverable or Pydantic
  validation failure → save raw/invalid payload to
  `_meta/queue_drafts/errors/<slug>.md` (diagnostic only, never interpreted as a
  valid profile), mark item `error` with short `detalle`, continue with next.
- **Infrastructure failure**: LLM unreachable / transport error surfaced by the
  call → abort the batch with exit 2 via `_manejar_errores`; items already
  updated remain updated, the current item stays `pendiente` (not marked error).
- Queue file is rewritten only on `--apply` and only when at least one item state
  changed; rewrite preserves untouched lines byte-stable except the updated lines.
- Exit code (`--apply`): 0 if no item ended in `error`; 1 if any item ended in
  `error`. `necesita_clarificación`/`ya_existe` do not make exit 1.

## Idempotency and no-overwrite

- Re-running `process --apply` skips non-`pendiente` items (including `error`).
- Existing draft file is never overwritten; collision yields a warning and marks
  processed pointing to the existing file.
- `add` never duplicates a `pendiente`/`necesita_clarificación` item.
- `errors/<slug>.md` is a diagnostic artifact; writing a new diagnostic for the
  same slug MAY overwrite the previous diagnostic file (documented exception,
  because the file is explicitly non-authoritative and regenerable). Drafts are
  never overwritten.

## Non-interactive behavior

- `--no-input` forces non-interactive resolution.
- Non-TTY stdin is treated as non-interactive (no prompt). This keeps cron/CI safe.

## Out of scope

- `--retry-errors` (future; reset manually by editing the line to pending).
- External wiki paths (`--wiki`) / `authors/` & `books/` layout.
- Bulk import (`--file`) beyond hand-editing the queue.
- Automatic promotion of drafts to `_meta/perfiles/`.
- Inline link scanning / wikilink enrichment.
- Queue compaction/pruning command.
- Multiple simultaneous compliance frameworks, per-project compliance profiles,
  and framework-specific validation rules (future).

## Open questions

- None blocking. (Future: a `--retry-errors` flag and a `--wiki` path are the
  natural extensions; both intentionally deferred.)
