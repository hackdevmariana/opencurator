# Tasks: fix-ingest-batch-and-quarantine

## 1. Artefactos (FASE 1)
- [x] 1.1 Crear proposal.md, design.md, tasks.md y los deltas de cli-layer
      (MODIFIED, ADDED, REMOVED) y core-ingestion (ADDED)
- [x] 1.2 Validar con `openspec validate 2026-12-13-fix-ingest-batch-and-quarantine --strict`
      y esperar la aprobación del usuario para la Fase 2

## 2. Fase 2 — implementación (tras aprobación)
- [x] 2.1 `core/ingestion/naming.py`: `sugerir_id_desde_nombre(ruta)` pura
- [x] 2.2 `cli/main.py`: `rutas: list[Path]`, expansión ordenada, hook
      `al_fallar` en `_ejecutar_lote`, cuarentena `raw/failed/` con sufijo
      numérico y resumen, integración del id sugerido en `_procesar_pdf`
- [x] 2.3 Tests core: `sugerir_id_desde_nombre` (convención, sin `__`,
      slug vacío)
- [x] 2.4 Tests CLI: lote con éxito; lote con fallos → `raw/failed/` + exit 1;
      ID semántico preservado; fallback al ID por LLM; archivo único intacto
- [x] 2.5 Fix: pasar `Path` a `convertir_pdf` para que sus mensajes de error
      (`ruta.name`) no lancen `'str' object has no attribute 'name'` ni
      enmascaren la causa real, con tests de regresión en lote y archivo único

## 3. Verificación
- [x] 3.1 `pytest tests/ -q` en verde
- [x] 3.2 `openspec validate 2026-12-13-fix-ingest-batch-and-quarantine --strict` en verde
