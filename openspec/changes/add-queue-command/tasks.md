# Tasks: add-queue-command

## FASE 1 — Spec (esta entrega)

- [x] 1.1 Confirmar decisiones con el usuario (formato de cola, estados, staging, detección de existentes, Pydantic, interacción, dry-run, duplicados, contexto).
- [x] 1.2 Redactar `proposal.md`, `design.md` y deltas de spec (`cli-layer` ADDED, `core-queue` ADDED, `perfil-schema` ADDED).
- [x] 1.3 Validar el change con `openspec validate add-queue-command --strict`.

## FASE 2 — Implementación (solo tras aprobación del spec)

- [ ] 2.1 Añadir `schemas/perfil.py` con `ObraDraft` y `PerfilDraft` (`extra="forbid"`, validaciones de tipo/autor/estado/origen).
- [ ] 2.2 Añadir `core/queue.py`: gramática parse/serialize determinista, modelo de item/estado, lectura/escritura de `_meta/queue.md` (preservando líneas no tocadas), y errores `ValueError` identificando la línea.
- [ ] 2.3 Implementar detección de existentes en `core/queue.py` delegando en `normalizar_autor`/slug (`core/names.py`, `schemas/documento.slugificar`) sin duplicar normalización.
- [ ] 2.4 Implementar `queue add` (creación de `_meta/queue.md`, dedupe por entidad normalizada + estado, flags `--tipo/--contexto/--autor`).
- [ ] 2.5 Implementar `queue list` (lectura y reporte por estado; sin LLM/escrituras).
- [ ] 2.6 Implementar `queue process` dry-run (solo pendientes, sin LLM/config, exit 1 si hay pendientes).
- [ ] 2.7 Implementar `queue process --apply`: resolución LLM fase 1 (candidatos + contexto), manejo de ambigüedad (TTY prompt / `--no-input` / no-TTY → `necesita_clarificación`), drafting fase 2 (solo resueltos), validación `PerfilDraft`, escritura de borrador con comentario de cumplimiento configurable (`compliance.framework`, genérico por defecto; `--no-compliance` lo suprime) + placeholder Referencias, colisión sin sobrescribir.
- [ ] 2.8 Implementar manejo de fallos: contenido inválido → `errors/<slug>.md` + estado `error` + continuar; infraestructura LLM → abortar exit 2 dejando ítem pendiente.
- [ ] 2.9 Añadir grupo `oc queue` (add/list/process) en `cli/main.py` con salida Rich, códigos de salida y `_manejar_errores`; sin config en add/list/dry-run; flag `--no-compliance`; extender `AppConfig` en `cli/config.py` con sección opcional `compliance` (`framework`, `custom_notice`, `extra="forbid"`).
- [ ] 2.10 Tests core (`tests/core/test_queue.py`): gramática round-trip, 5 estados, rechazo de líneas malformadas, dedupe, detección de existentes por slug+variante, idempotencia/no-sobrescritura, error de contenido vs infraestructura (LLM mockeado), y aviso de cumplimiento por framework (`none`/`fjhsb`/`custom`/`--no-compliance`).
- [ ] 2.11 Tests CLI (`tests/cli/test_queue.py`): add/list/process dry-run/apply, exit codes, `--no-input`, `--no-compliance`, falta de config/proyecto, colisión de borrador, mensajes amarillos/rojos, sin LLM en dry-run/ya_existe, y config inválida (`custom` sin `custom_notice` / valor desconocido) → exit 2.
- [ ] 2.12 Regenerar `docs/commands.md` (`.venv/bin/python scripts/generate_docs.py`) y verificar diff.
- [ ] 2.13 Verificación: `.venv/bin/python -m pytest tests/core/test_queue.py tests/cli/test_queue.py -q` y luego `.venv/bin/python -m pytest tests/ -q` en verde.
- [ ] 2.14 `openspec validate add-queue-command --strict` en verde y registro de evidencia.
