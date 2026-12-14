# Tasks: add-enrich-profiles-command

## 1. Artefactos (FASE 1)
- [x] 1.1 Crear proposal.md, design.md, tasks.md y los deltas ADDED de
      cli-layer y core-generation
- [x] 1.2 Validar con `openspec validate 2026-12-14-add-enrich-profiles-command --strict`
      y esperar la aprobación del usuario para la Fase 2

## 2. Fase 2 — módulo core
- [x] 2.1 Crear `core/generation/enrichment.py`: `ReferenciaContada`,
      compilación del patrón combinado (entidad + variantes, más específico
      primero) y `contar_referencias` (frontmatter + cuerpo, orden determinista)
- [x] 2.2 Implementar `aplicar_referencias`: parseo de líneas existentes por
      ruta relativa, refresco de contadores, conservación de referencias sin
      menciones y de líneas no parseables, reconstrucción de `## Referencias`
      preservando frontmatter y cuerpo byte a byte

## 3. Fase 2 — comando CLI
- [x] 3.1 Añadir `oc enrich-profiles [--apply]` en `cli/main.py` (tras
      `merge-profiles`): avisos de perfiles/documentos omitidos, líneas de
      dry-run + hint + exit 1, `--apply` con resumen y exit 0, `_meta/` ausente
      → error rojo exit 2, sin perfiles → amarillo exit 0, sin `config.yaml`
- [x] 3.2 Regenerar `docs/commands.md` con el comando nuevo

## 4. Fase 2 — tests
- [x] 4.1 `tests/core/generation/test_enrichment.py`: variantes, límites de
      palabra (`promises`), sin doble conteo, contador refrescado sin duplicar,
      referencia con 0 menciones conservada, líneas no parseables, orden desc,
      byte a byte y ausencia de escrituras
- [x] 4.2 `tests/cli/test_enrich_profiles.py`: dry-run no escribe y exit 1,
      `--apply` escribe con resumen y exit 0, idempotencia, `_meta/` ausente
      exit 2, sin perfiles exit 0, perfil y documento omitidos con aviso, sin
      `config.yaml`

## 5. Verificación
- [x] 5.1 `pytest tests/ -q` en verde
- [x] 5.2 `openspec validate 2026-12-14-add-enrich-profiles-command --strict` en verde
