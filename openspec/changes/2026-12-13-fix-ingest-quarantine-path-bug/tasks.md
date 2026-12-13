# Tasks: fix-ingest-quarantine-path-bug

## 1. Artefactos (FASE 1)
- [x] 1.1 Crear proposal.md, design.md, tasks.md y el delta cli-layer
      (MODIFIED + escenario del error real)
- [x] 1.2 Validar con `openspec validate 2026-12-13-fix-ingest-quarantine-path-bug --strict`
      y esperar la aprobación del usuario para la Fase 2

## 2. Fase 2 — verificación (tras aprobación)
- [x] 2.1 Confirmar el fix en `cli/main.py` (`convertir_pdf(Path(ruta))` y
      hook con `Path(valor)`) y que `core/ingestion/converters.py` no se tocó
- [x] 2.2 Confirmar los tests de regresión en `tests/cli/test_cli.py` (error
      real en lote, sin `'str' object has no attribute 'name'`, archivo en
      `raw/failed/`, exit 1)

## 3. Verificación
- [x] 3.1 `pytest tests/ -q` en verde
- [x] 3.2 `openspec validate 2026-12-13-fix-ingest-quarantine-path-bug --strict` en verde
