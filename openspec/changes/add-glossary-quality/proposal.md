## Why

El glosario generado tiene dos problemas de calidad. (1) Los encabezados salen
como slug (`### accion-humana`) aunque el render ya usa la forma más frecuente,
porque `extraer_metadatos` normaliza `conceptos` a slugs y destruye la forma
original («Acción humana») en la ingesta. (2) Algunas definiciones contienen
caracteres chinos porque Qwen 2.5 mezcla idiomas esporádicamente.

## What Changes

- `extraer_metadatos` deja de slugificar `conceptos`: se guarda la forma cruda
  (tildes y mayúsculas originales) y el slug pasa a ser solo la clave interna de
  agrupación del glosario. `tags` siguen normalizados a slugs (vocabulario
  controlado, sin consumidor visual).
- El prompt de definición exige responder únicamente en español.
- Una definición que contenga caracteres CJK se rechaza y el término usa el
  placeholder `_(definición no disponible)_`, reportándose como fallo.

## Capabilities

### New Capabilities
- Ninguna.

### Modified Capabilities
- `core-ingestion`: el requisito de `extraer_metadatos` cambia la normalización
  de `conceptos` (crudos) manteniendo `tags` como slugs.
- `core-generation`: requisitos ADDED de prompt solo en español y rechazo de
  definiciones con caracteres CJK.

## Impact

- Modificados: `core/ingestion/metadata.py`, `core/generation/glossary.py`,
  `tests/core/ingestion/test_metadatos.py`,
  `tests/core/generation/test_glossary.py`, `docs/DATA_MODEL.md` (ejemplo).
- Sin cambios de esquema ni dependencias. Las búsquedas y el perfil siguen
  funcionando (comparan texto normalizado).
- Los documentos ya ingeridos conservan slugs en `conceptos` hasta re-ingerirse.
