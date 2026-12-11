# Tasks: add-unpack-command

## 1. Artefactos (FASE 1)
- [x] 1.1 Crear proposal.md, design.md, tasks.md y el delta
      (cli-layer: ADDED `oc unpack`)
- [x] 1.2 Validar con `openspec validate 2026-12-11-add-unpack-command --strict`
      y esperar la aprobación del usuario para la Fase 2

## 2. Fase 2 — implementación (tras aprobación)
- [x] 2.1 `cli/main.py`: comando `unpack` con argumento opcional (default
      `.`), detección case-insensitive de `*.zip`, orden por nombre,
      extracción miembro a miembro sin sobrescritura, guardas de zip-slip,
      mensajes y exit codes exactos
- [x] 2.2 Tests en `tests/cli/test_unpack.py`: extrae un ZIP de prueba con
      estructura interna, no sobrescribe existentes, directorio inexistente
      exit 2, sin zips amarillo exit 0, case-insensitive, no recursivo,
      sin config.yaml/LLM/proyecto

## 3. Verificación
- [x] 3.1 `pytest tests/ -q` en verde (sin romper los existentes)
- [x] 3.2 `openspec validate 2026-12-11-add-unpack-command --strict` en verde
