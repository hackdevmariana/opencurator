# Tasks: add-analyze-relations

## 1. Artefactos (FASE 1)
- [x] 1.1 Crear proposal.md, design.md, tasks.md y deltas (core-generation ADDED, cli-layer ADDED)
- [x] 1.2 Validar con `openspec validate 2026-12-09-add-analyze-relations --strict` y esperar aprobación del usuario

## 2. Fase 2 — core (tras aprobación)
- [x] 2.1 `core/generation/relations.py`: `RelacionPropuesta` (frozen dataclass), constructor de prompt y `analizar_relaciones(base, llm, min_confianza=0.7)`
- [x] 2.2 Filtros y orden: umbral/rango de confianza, tipo canónico, existencia de docs, auto-relación, duplicados (existentes y en la misma respuesta), orden (origen, destino, tipo)
- [x] 2.3 Tests `tests/core/generation/test_relations.py`: mock LLM con propuestas, umbral, duplicados, docs inexistentes, JSON irrecuperable, proyecto vacío, resumen vs 500 palabras, min_confianza inválido

## 3. Fase 2 — CLI
- [x] 3.1 `cli/main.py`: comando `analyze-relations` (load_config + crear_llm, tabla, --output, mensajes verde/amarillo/rojo)
- [x] 3.2 Tests `tests/cli/test_analyze_relations.py`: tabla, --output JSON, sin propuestas, sin proyecto, umbral inválido

## 4. Verificación
- [x] 4.1 `pytest tests/ -q` en verde (sin romper los existentes)
- [x] 4.2 `openspec validate 2026-12-09-add-analyze-relations --strict` en verde
