# add-profile-variants-flag

## Why
El LLM devuelve formas del autor distintas de la entidad canónica ("Joseph A.
Schumpeter" vs "Joseph Alois Schumpeter"). Los perfiles ya soportan
`variantes` en el frontmatter y `oc rename-pdfs` ya normaliza con ellas, pero
la única forma de escribirlas es editar el Markdown a mano. `oc generate
profile` debe poder declararlas al generar.

## What Changes
- cli-layer (MODIFIED): `generate profile` acepta `--variantes "a,b,c"`
  (lista manual separada por comas) y `--auto-variantes` (mutaciones comunes
  del nombre). Sin flags → sin campo `variantes` nuevo (más allá de la
  preservación existente al regenerar).
- core-generation (ADDED): funciones puras `generar_variantes_automaticas` y
  `mergear_variantes`, más la fusión de variantes nuevas con las ya
  declaradas al renderizar.

## Capabilities

### New Capabilities
- None.

### Modified Capabilities
- `cli-layer`: requisito "the CLI MUST expose a generate command group".
- `core-generation`: requisito nuevo (ADDED) de funciones puras de variantes.

## Impact
- `core/generation/profile.py`: +2 funciones puras; `renderizar_markdown`
  con parámetro opcional `variantes_nuevas`
- `cli/main.py`: flags `--variantes` / `--auto-variantes` en `generate profile`
- `tests/core/generation/test_profile.py`, `tests/cli/test_generate_profile.py`
- Sin cambios en `schemas/`, `mcp_server/` ni `docs/commands.md` (solo
  docstrings de comandos de primer nivel; verificar al final)
