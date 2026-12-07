## Why

Los PDFs dejan en el cuerpo de los documentos saltos de línea artificiales,
guiones de separación silábica y líneas que solo contienen el número de página.
Eso degrada el texto para el usuario y hace que `hash_cuerpo` refleje una
versión sucia del documento. Ni `oc deduplicate` (cuerpos idénticos) ni
`oc checknames` (solo nombres) tocan el contenido.

## What Changes

- Nuevo `core/cleaning.py`:
  - `limpiar_contenido(texto)` elimina líneas de paginación, une palabras
    cortadas por guión, une líneas artificiales y limpia espacios/saltos
    excesivos, respetando bloques de código y estructura Markdown.
  - `actualizar_hash_cuerpo(ruta_md)` reescribe la línea `hash_cuerpo:` con el
    SHA-256 del cuerpo limpio, sin tocar el resto del frontmatter.
- Nuevo comando `oc normalize [ruta]` con `--page-numbering`, `--line-breaks` y
  `--dry-run`; recorre los `.md` de `00_inbox/`/`10_docs/` (o el archivo o
  directorio indicado), limpia solo el cuerpo, avisa y salta archivos sin
  frontmatter válido, muestra un diff en `--dry-run` y resume
  `Archivos procesados: N · Modificados: M`.

## Capabilities

### New Capabilities
- Ninguna.

### Modified Capabilities
- `cli-layer`: nuevo comando `normalize` para limpiar el contenido de los
  documentos.

## Impact

- Nuevos: `core/cleaning.py`, `tests/core/test_cleaning.py`,
  `tests/cli/test_normalize.py`.
- Modificado: `cli/main.py` (registro del comando).
- Sin cambios de esquema ni dependencias: reutiliza
  `DocumentoMetadata.calcular_hash`, `_documentos_del_proyecto`, `Panel`,
  `escape` y `_manejar_errores`.
