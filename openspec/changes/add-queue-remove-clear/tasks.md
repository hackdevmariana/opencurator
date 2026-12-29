# Tasks: add-queue-remove-clear

## FASE 1 — Spec (esta entrega)

- [x] 1.1 Leer el brief y verificar que `add-queue-command` está archivado (specs base en `openspec/specs/`).
- [x] 1.2 Reservar decisiones con el usuario: confirmación + `--yes` para `--all` con pendientes, flag explícito obligatorio en `clear`, dos requirements `ADDED`.
- [x] 1.3 Redactar `proposal.md`, `design.md` y deltas `ADDED` en `cli-layer` y `core-queue`.
- [x] 1.4 Validar el change con `openspec validate add-queue-remove-clear --strict`.

## FASE 2 — Implementación (solo tras aprobación del spec)

- [ ] 2.1 Añadir `eliminar_item` y `limpiar_cola` en `core/queue.py` reutilizando `_leer_estado_lineas` / `_escribir_estado` (preservación byte-stable de líneas no objetivo; `ValueError` si índice fuera de rango).
- [ ] 2.2 Tests core en `tests/core/test_queue_core.py`: índice 1-based, líneas/comments/blancos preservados, filtrado por estado, fuera de rango, header intacto, drafts/perfiles sin borrar.
- [ ] 2.3 Añadir columna `#` a `_tabla_queue` y comandos `queue remove` / `queue clear` en `cli/main.py` (sin config/LLM; `_manejar_errores`; `Confirm.ask` + `--yes` para `--all` con pendientes). **Actualizar los tests existentes de `list` de `add-queue-command` para esperar 6 columnas en lugar de 5.**
- [ ] 2.4 Tests CLI en `tests/cli/test_queue.py`: índice visible en `list`, remove válido/fuera de rango, clear sin flags/múltiples flags, `--processed`, `--errors`, `--all` confirmado/declinado/`--yes`/no-TTY sin `--yes`, nada que eliminar, línea malformada, proyecto no inicializado.
- [ ] 2.5 Regenerar `docs/commands.md` (`.venv/bin/python scripts/generate_docs.py`).
- [ ] 2.6 Verificación: `.venv/bin/python -m pytest tests/ -q` en verde y `openspec validate add-queue-remove-clear --strict`.

## FASE 3 — Cierre

- [ ] 3.1 Commit único con código, tests, docs y artefactos openspec (solo con confirmación).
- [ ] 3.2 `openspec archive add-queue-remove-clear` (solo con confirmación).
