## Why

`oc generate profile` acepta nombres de entidad que producen un slug vacío (por
ejemplo `.` o nombres sin caracteres alfanuméricos) y termina escribiendo un
archivo degenerado como `_meta/perfiles/.md`. Hay que rechazar esa entrada antes
de tocar el sistema de archivos.

## What Changes

- `cli/main.py`: `generate profile` valida el slug de la entidad al inicio; si
  el slug es vacío o no contiene ningún carácter alfanumérico, imprime un error
  rojo y sale con código 2 sin crear archivos.
- Tests: se cubre la entidad inválida (`.`) y se confirma que una entidad
  válida sigue generando su perfil.

## Capabilities

### New Capabilities
- (ninguna)

### Modified Capabilities
- `cli-layer`: validación de entrada de `oc generate profile`.

## Impact

- Modificados: `cli/main.py`, `tests/cli/test_generate_profile.py`.
- Sin cambios en `core/generation/profile.py`, `schemas/` ni `mcp_server/`.
