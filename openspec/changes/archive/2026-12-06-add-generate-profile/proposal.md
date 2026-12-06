## Why

`generate profile` es un stub. Los documentos contienen menciones dispersas de
personas, conceptos y organizaciones (autor, tags, conceptos, cuerpo) sin forma
de consolidarlas en una ficha: no hay visibilidad de qué ideas, obras y
documentos rodean a una entidad de la base de conocimiento.

## What Changes

- `generate profile <nombre_entidad>` deja de ser stub y escribe
  `_meta/perfiles/<slug>.md`.
- Nueva capa de lógica en `core/generation/profile.py`: búsqueda de menciones
  en metadatos y cuerpo de todos los documentos, construcción de contexto y
  renderizado del Markdown (pura, con LLM inyectado).
- Secciones: Resumen (2-3 frases, LLM), Ideas clave / Contribuciones (bullets,
  LLM), Obras mencionadas (LLM a partir del contexto), Referencias cruzadas
  (enlaces relativos con recuento de menciones).
- Tres llamadas al LLM independientes (una por sección), con placeholder y
  aviso ante fallo parcial sin abortar.
- Entidad ausente → error claro y accionable, exit 2.

## Capabilities

### New Capabilities
- Ninguna (amplía `core-generation`).

### Modified Capabilities
- `core-generation`: requisitos ADDED de búsqueda de menciones, secciones del
  perfil y formato de salida.
- `cli-layer`: el requisito del grupo `generate` deja de exigir que `profile`
  sea stub; exige la generación real con los códigos 0/1/2.

## Impact

- Nuevos: `core/generation/profile.py`,
  `tests/core/generation/test_profile.py`,
  `tests/cli/test_generate_profile.py`,
  `openspec/changes/add-generate-profile/`.
- Modificados: `cli/main.py` (`generate_profile` real), baseline de
  `core-generation` y `cli-layer` al archivar.
- Sin cambios en ingestión, esquemas ni config. Sin dependencias nuevas.
