## Why

Los archivos que llegan al inbox traen nombres con paréntesis, corchetes,
barras y espacios que rompen rutas, hashes y frontmatter. Hoy no hay ninguna
herramienta del proyecto para limpiarlos antes de ingerir, y hacerlo a mano es
propenso a errores (copiar/pegar scripts que pierden tildes o mayúsculas).

## What Changes

- Nuevo comando `oc rename` que normaliza nombres de archivo en 3 pasos:
  1. elimina los caracteres peligrosos `()[]{}\/#?*:'"<>|`,
  2. reemplaza cada espacio por un guion bajo,
  3. limpia `_` y `-` del inicio y del final del *stem* (conservando la
     extensión).
- Conserva tildes (á, é, í, ó, ú, ñ) y mayúsculas/minúsculas; NO colapsa
  espacios múltiples (dos espacios → dos guiones bajos).
- Modos: archivo único, directorio (solo PDF por defecto), `--all` (todos los
  archivos salvo YAML y dotfiles), `--dry-run` y `--yes`.
- Protecciones: nunca renombra YAML, nunca sobrescribe un archivo existente y
  resuelve las colisiones de nombre con un sufijo numérico (`fichero-1.pdf`).
- Pide confirmación antes de aplicar y muestra una tabla Rich `Antes`/`Después`.

## Capabilities

### New Capabilities
- Ninguna (amplía `cli-layer`).

### Modified Capabilities
- `cli-layer`: nuevos requisitos para `oc rename` (normalización, alcance por
  archivo/directorio/`--all`, `--dry-run`, `--yes`, sufijado ante colisiones y
  exclusión de YAML).

## Impact

- Nuevos: `cli/rename.py` (normalización y planificación, sin Rich/Typer),
  `tests/cli/test_rename.py`, `openspec/changes/add-cli-rename/`.
- Modificados: `cli/main.py` (registro del comando, tabla y confirmación) y el
  baseline `openspec/specs/cli-layer/spec.md` al archivar.
- Sin cambios en `core/`, config ni pipeline de ingesta. Sin dependencias nuevas.
