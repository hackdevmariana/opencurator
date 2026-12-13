# add-author-normalization-rename-pdfs

## Why
El LLM devuelve formas variadas del autor (Joseph A. Schumpeter, Joseph
Schumpeter, Schumpeter) y `oc rename-pdfs` genera nombres de archivo
inconsistentes entre ejecuciones. Los perfiles de `_meta/perfiles/` ya
declaran la entidad canónica; reutilizarlos normaliza el autor propuesto al
nombre canónico antes de construir el filename.

## What Changes
- core-generation (MODIFIED): el frontmatter de `_meta/perfiles/<slug>.md`
  acepta un campo opcional `variantes: list[str]` con formas alternativas
  del nombre (perfiles existentes sin `variantes` siguen conformes) y al
  regenerar un perfil se preserva la lista `variantes` ya declarada.
- core-extraction (ADDED): función pura
  `normalizar_autor_desde_perfiles(autor, perfiles_dir) -> str | None` que
  solo lee los `*.md` del directorio, compara `autor` (case-insensitive,
  sin tildes, espacios colapsados) contra `entidad` y cada `variante`, y
  devuelve la entidad canónica o `None`.
- cli-layer (MODIFIED): `oc rename-pdfs` normaliza el autor devuelto por el
  LLM; sin coincidencia marca la fila `⚠️ Autor no normalizado` con
  propuesta `-` y NO renombra; al final, si hay autores sin normalizar,
  imprime el aviso amarillo exacto con el conteo y el comando
  `oc generate profile`.

## Capabilities

### New Capabilities
- None.

### Modified Capabilities
- `core-generation`: formato del frontmatter de perfil (+ `variantes`) y
  preservación al regenerar.
- `core-extraction`: requisito ADDED de normalización de autores.
- `cli-layer`: requisito `rename-pdfs` MODIFIED con la integración.

## Impact
- `core/extraction/author_normalizer.py` (nuevo, solo lectura)
- `core/generation/profile.py`: preservar `variantes` previas al renderizar
- `cli/main.py`: integración en `rename-pdfs` + estado y resumen nuevo
- `tests/core/extraction/test_author_normalizer.py` (nuevo)
- `tests/core/generation/test_profile.py`: preservación de `variantes`
- `tests/cli/test_rename_pdfs.py`: tests existentes actualizados + nuevos
- Sin cambios en `schemas/`, `mcp_server/` ni `core/query.py`.
