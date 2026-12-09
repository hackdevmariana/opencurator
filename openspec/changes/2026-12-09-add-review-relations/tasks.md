# Tasks: add-review-relations

## 1. Artefactos (FASE 1)
- [x] 1.1 Crear proposal.md, design.md, tasks.md y los deltas
      (core-query MODIFIED, cli-layer ADDED)
- [x] 1.2 Validar con `openspec validate 2026-12-09-add-review-relations --strict`
      y esperar aprobación del usuario

## 2. Fase 2 — core (tras aprobación)
- [x] 2.1 `core/query.py`: `añadir_relacion` acepta `origen_relacion` y
      `estado_relacion` (default `manual`/`verificado`), valida contra los
      Literales con `ValueError` antes de cualquier otra comprobación; resto
      del comportamiento intacto
- [x] 2.2 `cli/main.py`: comando `oc review-relations [ruta]` con panel Rich,
      menú `a/p/r/s`, duplicado amarillo, resumen verde, sin config/LLM

## 3. Fase 2 — tests
- [x] 3.1 `tests/core/test_query.py`: `origen_relacion="ia"` +
      `estado_relacion="propuesto"` persiste; `origen_relacion="bot"` o
      `estado_relacion="pendiente"` → `ValueError` sin escribir
- [x] 3.2 `tests/cli/test_review_relations.py`: aceptar, rechazar, duplicado
      amarillo, JSON inexistente exit 2, JSON vacío amarillo exit 0, resumen
      final, salir conservando decisiones, sin proyecto exit 2

## 4. Verificación
- [x] 4.1 `pytest tests/ -q` en verde (sin romper los existentes)
- [x] 4.2 `openspec validate 2026-12-09-add-review-relations --strict` en verde
