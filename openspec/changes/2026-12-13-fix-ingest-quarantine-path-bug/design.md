# Design: fix-ingest-quarantine-path-bug

## Context
En lote, un fallo de conversión hacía que el hook de cuarentena mostrara
`AttributeError: 'str' object has no attribute 'name'`. `converters.py`
(actualizado manualmente por el usuario para límites de PDF y mensajes de
error) usa `ruta.name` en sus tres ramas de error, y el CLI le pasaba un
`str`, por lo que el `AttributeError` sustituía al `ValueError` real solo en
las rutas de fallo.

## Decisions

1. **Causa raíz documentada**: el hook `al_fallar`/`_cuarentenar_pdf` ya
   normalizaba con `Path(valor)`; el `str.name` estaba en las ramas de error de
   `convertir_pdf`. La normalización relevante es la de la entrada a
   `convertir_pdf`, no la del hook.
2. **Punto del fix**: `_procesar_pdf` llama `convertir_pdf(Path(ruta))`. Es
   seguro porque `convertir_pdf` hace `Path(ruta)` internamente y
   `str(path)` para MarkItDown.
3. **Comportamiento observable inalterado**: aviso amarillo `⚠️ Falló
   <nombre>: <mensaje>`, movimiento a `raw/failed/` (con sufijo numérico),
   resumen final y exit 1 (0 si todo va bien). Lo único que cambia es que
   `<mensaje>` es ahora el error subyacente real, nunca un error interno de
   implementación.
4. **Invariante**: `core/ingestion/converters.py` no se toca.
5. **Retroactividad**: el fix ya está en `cli/main.py` (commit `5d06c83`) y los
   tests de regresión existen; esta FASE 2 es de verificación, no de código
   nuevo, salvo que se detecte una regresión.

## Risks / Trade-offs
- El requisito MODIFIED depende de que
  `fix-ingest-batch-and-quarantine` esté archivado (hecho): su header ya está
  en `openspec/specs/cli-layer/spec.md`.
- Si un futuro llamador vuelve a pasar un `str` a `convertir_pdf`, el bug
  reaparece; el escenario nuevo y los tests lo fijan como contrato.
