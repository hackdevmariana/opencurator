# fix-ingest-quarantine-path-bug

## Why
En modo lote, cuando un PDF fallaba durante la conversión, el aviso de
cuarentena mostraba `AttributeError: 'str' object has no attribute 'name'` en
lugar del error real de `core/ingestion`. El `AttributeError` nacía en las ramas
de error de `convertir_pdf` (que construyen el mensaje con `ruta.name`) porque
el CLI le pasaba un `str`; solo afectaba a los PDFs que fallaban (4 de 16 en un
lote real) y enmascaraba la causa (corrupto, escaneado, límite excedido).

El fix ya está implementado en `cli/main.py` (`_procesar_pdf` pasa
`Path(ruta)` a `convertir_pdf`); este change lo fija en la especificación y lo
cubre con tests de regresión.

## What Changes
- cli-layer (MODIFIED): el aviso de cuarentena de `ingest pdf` MUST reportar el
  error subyacente de conversión/metadata y MUST NOT exponer un error interno
  de implementación; las rutas usadas para nombrar o mover MUST tratarse como
  `Path`. Nuevo escenario: el aviso muestra el error real.
- Sin cambios de comportamiento observable: aviso amarillo, movimiento a
  `raw/failed/` y exit 1 se mantienen.

## Capabilities

### New Capabilities
- None.

### Modified Capabilities
- `cli-layer`: requisito "ingest pdf MUST accept multiple paths and quarantine
  failed files".

## Impact
- `cli/main.py`: sin cambios nuevos (fix ya presente en `5d06c83`)
- `tests/cli/test_cli.py`: tests de regresión ya presentes (se verifica su
  vigencia)
- NO se modifica `core/ingestion/converters.py` (actualizado manualmente)
