# Tasks: add-analyze-relations-candidates

## 1. Artefactos (FASE 1)
- [x] 1.1 Crear proposal.md, design.md, tasks.md y deltas (core-generation
      MODIFIED, cli-layer MODIFIED)
- [x] 1.2 Validar con `openspec validate 2026-12-09-add-analyze-relations-candidates --strict`
      y esperar aprobación del usuario

## 2. Fase 2 — core (tras aprobación)
- [x] 2.1 `core/generation/relations.py`: firma con `candidatos` y `progreso`;
      modo candidato (prompt por par, una llamada por candidato, ids del
      candidato, `[]` tolerado)
- [x] 2.2 Validación previa (umbral → proyecto → ids de candidatos) y filtros/
      orden compartidos con el modo completo
- [x] 2.3 Quitar el `print` DEBUG de relations.py
- [x] 2.4 Tests `tests/core/generation/test_relations.py`: mock con candidatos
      (una llamada por candidato, prompt con Documento A/B y señales, respuesta
      sin ids, `[]` parcial, ids desconocidos, callback de progreso, lista
      vacía, umbral)

## 3. Fase 2 — CLI
- [x] 3.1 `cli/main.py`: `--candidates` y `--candidates-file`, lectura y
      parseo de candidates.json, progreso `Analizando candidato i/N...`
- [x] 3.2 Tests `tests/cli/test_analyze_relations.py`: archivo por defecto,
      archivo personalizado, archivo inexistente, JSON inválido, progreso
      visible, `[]` amarillo sin llamadas, `--candidates` + `--output`

## 4. Verificación
- [x] 4.1 `pytest tests/ -q` en verde (sin romper los existentes)
- [x] 4.2 `openspec validate 2026-12-09-add-analyze-relations-candidates --strict` en verde
