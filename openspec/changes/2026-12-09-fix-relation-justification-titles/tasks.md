# Tasks: fix-relation-justification-titles

## 1. Artefactos (FASE 1)
- [x] 1.1 Crear proposal.md, design.md, tasks.md y delta (core-generation
      MODIFIED)
- [x] 1.2 Validar con `openspec validate 2026-12-09-fix-relation-justification-titles --strict`
      y esperar aprobación del usuario

## 2. Fase 2 — core (tras aprobación)
- [x] 2.1 `core/generation/relations.py`: helper `_reemplazar_documentos` +
      reescritura de `justificacion` en la rama de candidatos (antes de
      `_construir`), títulos con `leer_metadatos` cacheados por id
- [x] 2.2 Sin cambios en el modo `candidatos=None` ni en prompts/CLI
- [x] 2.3 Tests `tests/core/generation/test_relations.py`: justificación con
      "Documento A ... Documento B" → títulos reales; modo sin candidatos NO
      reemplaza; sensibilidad a mayúsculas

## 3. Verificación
- [x] 3.1 `pytest tests/ -q` en verde (sin romper los existentes)
- [x] 3.2 `openspec validate 2026-12-09-fix-relation-justification-titles --strict` en verde
