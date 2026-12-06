## Why

El perfil de entidad ya existe, pero la spec archivada de `add-generate-profile`
no cubre cuatro decisiones aprobadas después: truncado de contexto (mismo patrón
que el glosario), rechazo de secciones en CJK, un modo `--quick` de una sola
llamada para entidades con 1-2 menciones, y marcar las obras generadas por la IA
con `origen: ia` en YAML para verificación humana.

## What Changes

- El contexto enviado a cada llamada del perfil se trunca a 2000 caracteres con
  el marcador `... [contexto truncado]`, reutilizando los helpers del glosario.
- Las secciones cuyo contenido final contenga caracteres CJK se rechazan como
  fallo de sección (placeholder `_(no disponible)_` y fallo reportado).
- Nuevo flag `--quick`: una sola llamada genera resumen, ideas y obras.
- El perfil incorpora un frontmatter YAML con `entidad`, `generado` y `obras`
  (cada obra con `origen: ia`); el Markdown con `# Perfil:` sigue debajo.
- Los prompts del perfil exigen responder únicamente en español.

## Capabilities

### New Capabilities
- Ninguna.

### Modified Capabilities
- `core-generation`: secciones del perfil con truncado, rechazo CJK, modo
  rápido y frontmatter YAML de obras.
- `cli-layer`: `generate profile` acepta `--quick`.

## Impact

- Modificados: `core/generation/profile.py`, `cli/main.py`,
  `tests/core/generation/test_profile.py`, `tests/cli/test_generate_profile.py`.
- Sin cambios de esquema ni dependencias (PyYAML ya es dependencia).
- El formato del perfil cambia (frontmatter YAML); los perfiles ya generados no
  se migran.
