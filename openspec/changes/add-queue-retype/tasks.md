## 1. Spec (FASE 1 - no implementar hasta aprobación)

- [x] 1.1 Revisar specs base: `core-queue` (gramática, estados, headers reales, removals index-based, invariantes de duplicado), `cli-layer` (remove/clear, exit codes, mensajes), invariantes AGENTS (duplicados amarillo/exit 0, byte-stability, cero LLM/config).
- [x] 1.2 Delta ADDED `core-queue`: retype index-based + edición mínima + obra→autor elimina meta + duplicado activo (espejo de add) + no toca drafts/perfiles + sin LLM/config.
- [x] 1.3 Delta ADDED `cli-layer`: sintaxis, orden de validación determinista, mensajes/avisos exactos, exit codes, escenarios.
- [x] 1.4 proposal.md + design.md (edge cases, matrices, decisiones resueltas D1-D6, test plan C1-C12 / X1-X14).
- [x] 1.5 `openspec validate add-queue-retype --strict`.

## 2. Implementación core (FASE 2 - tras aprobación)

- [ ] 2.1 Función de mutación en `core/queue.py` (dataclass de resultado congelada): validación de tipo (defensa, `TIPOS_COLA`), resolución de índice, edición mínima de la línea (token `[tipo]` + borrado segmento meta `autor` en obra→autor), duplicado activo → no escribe, byte-stable, sin tocar drafts/perfiles, sin dependencias nuevas.
- [ ] 2.2 Tests core según test plan del design (C1-C12) en `tests/core/test_queue_core.py`.

## 3. Implementación CLI (FASE 3)

- [ ] 3.1 Subcomando `retype` en `cli/main.py` (thin): arg `str` + `--tipo` requerido, orden de validación, mensajes exactos, avisos previos a la confirmación, exit codes.
- [ ] 3.2 Tests CLI según test plan (X1-X14) en `tests/cli/test_queue.py`.
- [ ] 3.3 Regenerar `docs/commands.md` (`python scripts/generate_docs.py`).
- [ ] 3.4 `pytest tests/ -q` verde.

## 4. Verificación

- [ ] 4.1 `openspec validate add-queue-retype --strict`.
- [ ] 4.2 `pytest tests/ -q` sin regresiones.
- [ ] 4.3 Sin cambios en `pyproject.toml`, `mcp_server/`, prompts/LLM, `schemas/`; `_meta/queue_drafts/` y `_meta/perfiles/` intactos por retype.

## Acceptance Criteria

- [ ] AC1 (sintaxis): `oc queue retype <index> --tipo <t>` usa el índice 1-based de `oc queue list` y solo tipos `autor|obra|concepto`.
- [ ] AC2 (errores): índice no entero/fuera de rango, tipo inválido, proyecto no inicializado, línea malformada → rojo exit 2 sin escribir; mismo tipo y duplicado activo → amarillo exit 0 sin escribir.
- [ ] AC3 (éxito): mensaje verde exacto `✓ Cambiado tipo: [old] <entidad> → [new] <entidad>`, exit 0; solo cambia el token de tipo de la línea objetivo; resto de la línea y del fichero byte-idéntico.
- [ ] AC4 (gramática): `obra → autor` elimina la meta `autor` (con aviso que incluye el valor), metas restantes preservadas, la línea resultante parsea (round-trip `leer_items`).
- [ ] AC5 (estados): funciona en los 5 estados; avisos en `procesado`/`necesita_clarificación`/`error` según matriz (D3 preserva+avisa); sin tocar drafts ni perfiles; sin config.yaml ni LLM.
- [ ] AC6 (duplicado): espejo de `add` (amarillo, no escribe, exit 0).
- [ ] AC7 (calidad): pytest verde, `docs/commands.md` regenerado, `validate --strict`, sin dependencias nuevas.
