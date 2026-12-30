# Tasks: add-scan-command

## FASE 1 — Spec (esta entrega)
- [x] 1.1 Confirmar decisiones con el usuario (traversal, escritura, dedupe, $...$, ámbito).
- [x] 1.2 Redactar `proposal.md`, `design.md` y deltas (`core-scan`, `cli-layer`).
- [x] 1.3 Validar el change con `openspec validate add-scan-command --strict`.

## FASE 2 — Implementación (solo tras aprobación del spec)
- [x] 2.1 `core/scan.py`: extracción de enlaces (wikilink + `$...$`, exclusiones de código, reglas de salto) con tests core en TDD.
- [x] 2.2 `core/scan.py`: `seleccionar_archivos` (recursivo + `EXCLUIDAS` + orden estable) con tests core.
- [x] 2.3 `core/scan.py`: `planificar_escaneo` (dedupe perfiles/cola/primera aparición, `ResultadoEscaneo`) con tests core.
- [x] 2.4 `cli/main.py`: comando `scan` (dry-run/`--apply`/`--tipo`, tabla Rich, mensajes, exit codes) con tests CLI en TDD.
- [x] 2.5 Regenerar `docs/commands.md` con `python scripts/generate_docs.py`.
- [x] 2.6 `pytest tests/ -q` en verde y `openspec validate add-scan-command --strict`.
