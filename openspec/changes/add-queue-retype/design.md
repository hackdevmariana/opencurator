## CLI interface

`oc queue retype <index> --tipo <nuevo_tipo>`

- `<index>`: `str` argument (manual integer conversion, same as `remove` so the error message is controlled), 1-based, same index as `oc queue list`.
- `--tipo`: required option, no default, value ∈ {`autor`, `obra`, `concepto`} (source of truth `TIPOS_COLA`).
- Single index only; no `--dry-run`, no other flags.
- Group: `queue_app`; decorators `@_manejar_errores` + `_validar_proyecto_queue()`; no `config.yaml`, no LLM.

## Behavior (step by step)

1. Validate project (`_meta/` exists) → else red + exit 2.
2. Validate `--tipo` against `TIPOS_COLA` → else red `Tipo '<x>' inválido; valores permitidos: autor, obra, concepto`, exit 2.
3. Parse index: the argument MUST be converted as an integer string (`int()` conversion). A non-integer string → red `Índice inválido: '<s>'. Usa un número entero positivo.`, exit 2. (Note: `"0"` / `"-1"` are integer strings and are handled in step 4 as out of range, not as "non-integer".)
4. Read and parse `_meta/queue.md` (missing file = 0 items). Parsing validates grammar line by line (same parser as `list`/`remove`); the first line that does not match the canonical grammar aborts with a red error identifying the line, exit 2, **no write**. This happens during read, before index resolution (G1): `N` is only knowable after parsing, so malformed-line detection precedes the range check. Then resolve the index over the parsed item list (comments/blanks excluded, file order): an integer ≤ 0 or > N → red `Índice <n> fuera de rango (la cola tiene <m> ítem(s)).`, exit 2.
5. Same type? → yellow `Aviso: el ítem ya es de tipo <tipo>.`, exit 0, **no write**.
6. Duplicate active? Compute key `(nuevo_tipo, clave_entidad(nuevo_tipo, entidad))`; if another item in `pendiente`/`necesita_clarificación` holds it → yellow `Aviso: ya existe en la cola: <línea existente>`, exit 0, **no write** (mirror `add`). The reported `<línea existente>` is the item's canonical serialization (same rendering as `add`), not the raw file text (G4).
7. Mutate: rewrite ONLY the target line — replace the `[<tipo>]` token after the checkbox prefix; entity + metas (keys, values, order, spacing) + line ending byte-preserved. If old type = `obra` and new ≠ `obra`: additionally remove the `autor:` meta segment; remaining metas keep relative order and text; result MUST parse.
8. Emit yellow warnings (BEFORE the green confirmation), as applicable (see warning matrix). When multiple warnings apply, emit them in this fixed order (G3): (1) procesado, (2) obra→non-obra `autor`-meta removal, (3) stale state (`necesita_clarificación`/`error`).
9. Print green confirmation (last line): `✓ Cambiado tipo: [<viejo>] <entidad> → [<nuevo>] <entidad>` — exit 0.
10. Never touch `_meta/queue_drafts/`, `_meta/perfiles/`, or `borrador:`/`procesado:` metas; all non-target lines byte-stable.

## Error / no-op matrix

| Caso | Mensaje (normativo) | Color | Exit | Escribe |
|---|---|---:|---:|---:|
| proyecto no inicializado | `No se encontró '_meta/'. Ejecuta 'oc init' primero.` | rojo | 2 | no |
| `--tipo` inválido | `Tipo '<x>' inválido; valores permitidos: autor, obra, concepto` | rojo | 2 | no |
| índice no entero | `Índice inválido: '<s>'. Usa un número entero positivo.` | rojo | 2 | no |
| índice fuera de rango | `Índice <n> fuera de rango (la cola tiene <m> ítem(s)).` | rojo | 2 | no |
| línea malformada | (mensaje del parser identificando la línea) | rojo | 2 | no |
| mismo tipo | `Aviso: el ítem ya es de tipo <tipo>.` | amarillo | 0 | no |
| duplicado activo | `Aviso: ya existe en la cola: <línea>` | amarillo | 0 | no |
| éxito | `✓ Cambiado tipo: [old] <entidad> → [new] <entidad>` | verde | 0 | sí |

## Warning matrix by state

| Estado | Aviso | Razón |
|---|---|---|
| `pendiente` | — | camino feliz (luego `process` con el tipo nuevo) |
| `procesado` | `Aviso: el ítem está procesado; el borrador existente no se regenera.` | el borrador existe; retype no lo toca |
| `ya_existe` | — | no hay borrador que regenerar; perfiles intactos |
| `necesita_clarificación` | `Aviso: El ítem conserva estado 'necesita_clarificación' del tipo anterior; 'oc queue process' no lo re-evaluará hasta que se resetee a 'pendiente'.` | preserva candidatos (D3); no auto-reset |
| `error` | igual que `necesita_clarificación` con `estado='error'` | preserva detalle (D3); no auto-reset |
| `obra → autor` (cualquier estado) | `Aviso: se eliminó la meta 'autor: <valor>' (solo válida en ítems obra).` | gramática: `autor` meta solo en `obra` (obligatorio eliminar) |

Warnings are emitted before the green confirmation. When several apply, the fixed order is: (1) `procesado`, (2) `obra → autor` meta removal, (3) stale state (`necesita_clarificación`/`error`) (G3, matches implementation).

## Minimal-edit rationale

`_actualizar_linea` + `serializar_item` re-serializes the whole line and would reorder metas if the file is not in canonical order (manual edit / older version). `retype` substitutes the `[<tipo>]` token at its deterministic position (immediately after the checkbox prefix); the entity MUST NOT contain `]` per grammar, so there is no ambiguity. For `obra → autor` it also removes only the ` · autor: <valor>` meta segment (or promotes the next meta when `autor` was first), keeping remaining metas' order and text. This guarantees "preserve all other metadata" at byte level. The resulting line MUST still parse under the canonical grammar.

## Affected files

(see `proposal.md`; planning only) — `core/queue.py`, `cli/main.py`, `tests/core/test_queue_core.py`, `tests/cli/test_queue.py`, `docs/commands.md`. Not affected: `mcp_server/`, `pyproject.toml`, prompts/LLM, `schemas/`, `core/ingestion/`, `AGENTS.md`, drafts/profiles.

## Test plan

### Core (`tests/core/test_queue_core.py`)

- C1 happy path: type token changes; contexto/meta byte-identical; other lines (header/comment/blank/non-target) byte-identical; line ending preserved.
- C2 index out of range (0, negative, N+1) and empty/missing queue → `ValueError` with count `Índice <n> fuera de rango (la cola tiene <m> ítem(s)).`, file unchanged. (A non-integer index is the CLI's responsibility: `Índice inválido: '<s>'. Usa un número entero positivo.`; see X3/G2.)
- C3 same type → no-op, file not written.
- C4 invalid tipo → `ValueError` listing `TIPOS_COLA`, no write.
- C5 `obra → autor` removes `autor` meta; remaining metas keep order/text; resulting line round-trips through `leer_items` (same state, type changed).
- C6 `autor → obra` changes only token; round-trip parses.
- C7 `procesado`: type changes, `borrador`/`procesado` metas preserved, draft file bytes untouched.
- C8 duplicate active (pendiente and necesita_clarificación) → no write, reports existing line.
- C9 all five states parametrized → mutation + round-trip, state identical except type.
- C10 drafts/profiles snapshot unchanged (never touched).
- C11 fixture with header/comments/blanks → untouched lines byte-identical.
- C12 malformed queue line → `ValueError` identifying the line, no write.

### CLI (`tests/cli/test_queue.py`)

- X1 success: exact green message `✓ Cambiado tipo: [autor] X → [concepto] X`, exit 0.
- X2 index 99 → red exit 2, file intact.
- X3 index `abc` → red exit 2.
- X4 tipo `foo` → red listing `autor, obra, concepto`, exit 2.
- X5 missing `--tipo` → usage error exit 2.
- X6 same type → yellow "ya es de tipo", exit 0, file unchanged.
- X7 `procesado` → yellow draft-not-regenerated warning, exit 0.
- X8 `obra → autor` → yellow warning with removed value, exit 0, `oc queue list` still renders.
- X9 `necesita_clarificación` → yellow stale-state warning (exact D3 text), exit 0.
- X10 duplicate → yellow "ya existe en la cola" naming the existing line in canonical serialization (mirror `add`), exit 0, file unchanged.
- X11 project not initialized → red exit 2.
- X12 no `config.yaml` → succeeds.
- X13 malformed queue line → red exit 2.
- X14 integration: after retype, `oc queue list` shows the new type.

## Resolved decisions

1. Duplicate → mirror `add` (yellow, no write, exit 0). (user)
2. Stale state → preserve + yellow warning, no auto-reset; future `oc queue reset` possible. (user)
3. Validation order: project → tipo → index → same-type → duplicate → mutate. (spec)
4. Single index (MVP). (brief)
5. Minimal in-place token edit, not full re-serialization. (spec)
6. `procesado` warns; `ya_existe` no warning; `pendiente` no warning. (spec/brief)
