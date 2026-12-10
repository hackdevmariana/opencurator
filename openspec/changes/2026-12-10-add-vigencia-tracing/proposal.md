# add-vigencia-tracing

## Why
El conocimiento envejece en silencio: un dato verificado hace un año sigue
marcado como "vigente" sin que nadie lo cuestione. Luis propone trazar cuándo,
quién, con qué confianza y hasta cuándo vale cada documento, y detectar los que
llevan demasiado tiempo sin verificación — para que el conocimiento evolucione
sin pudrirse silenciosamente.

## What Changes
- revision-schema (MODIFIED): `VigenciaMetadata` gana los campos opcionales de
  trazabilidad `fecha_verificacion`, `verificado_por`, `fuente_verificacion`,
  `nivel_confianza` (alto|medio|bajo|sin_verificar) y `caduca_en` (todos None
  por defecto), con validación cruzada: un bloque con datos de trazabilidad en
  estado `vigente` exige `fecha_verificacion`; los documentos legados sin
  trazabilidad siguen validando sin cambios.
- core-query (ADDED): funciones puras `documentos_vencidos(base, dias_max=180,
  ahora=None)` y `vigencia_caducada(base, ahora=None)` que devuelven el
  dataclass congelado `DocumentoVencido`, más `actualizar_vigencia(...)` que
  reescribe el frontmatter con el patrón `añadir_nota` (cuerpo byte a byte).
- core-query (MODIFIED): `Estadisticas` gana `vencidos: int` (umbral por
  defecto de 180 días).
- cli-layer (ADDED): `oc check-vigencia [--dias N] [--caducados]` (sin LLM ni
  config.yaml) y `oc verify <documento> [--fuente] [--confianza] [--caduca-en]
  [--verificador]`.
- cli-layer (MODIFIED): el panel `Documentos` de `oc stats` muestra siempre
  `Vencidos: N` y una tabla `Por nivel de confianza` cuando N > 0 (sobre los
  vencidos).

## Capabilities

### New Capabilities
- None.

### Modified Capabilities
- `revision-schema`: campos de trazabilidad en `VigenciaMetadata` + validación
  cruzada estado/fecha.
- `core-query`: funciones de vencidos/caducidad/verificación y conteo en
  estadísticas.
- `cli-layer`: comandos `check-vigencia` y `verify`, y panel de stats.

## Impact
- `schemas/revision.py` (VigenciaMetadata), `cli/config.py` (campo opcional
  `curador` en AppConfig — `extra="forbid"` exige declararlo)
- `core/query.py` (`DocumentoVencido`, `documentos_vencidos`,
  `vigencia_caducada`, `actualizar_vigencia`, `Estadisticas.vencidos`)
- `cli/main.py` (`check-vigencia`, `verify`, `_panel_documentos`)
- Tests: `tests/schemas/test_revision_schema.py`, `tests/core/test_query.py`,
  `tests/cli/test_check_vigencia.py` (nuevo), `tests/cli/test_verify.py`
  (nuevo), `tests/cli/test_stats.py`
- `docs/DATA_MODEL.md` (bloque VigenciaMetadata)
- Sin dependencias nuevas. `check-vigencia` no toca config ni LLM; `verify`
  solo lee config para el verificador por defecto (fallback `manual`).
