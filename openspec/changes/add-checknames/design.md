## Context

El proyecto ya tiene `_documentos_del_proyecto()` (00_inbox + 10_docs),
`_es_interactivo()` (usada por `deduplicate`), `CARACTERES_PELIGROSOS` en
`cli/rename.py` y el patrón de `Prompt.ask` con `choices` de `deduplicate`.
`DocumentoMetadata.desde_markdown` exige frontmatter válido, pero aquí hay que
mostrar también archivos rotos, así que el cuerpo se separa con un split de
`---` (como `core.generation.profile._leer_cuerpo`).

## Goals / Non-Goals

**Goals**
- Revisión guiada archivo por archivo con contexto visible (nombre + cuerpo).
- Renombrado seguro con validación, confirmación de sobrescritura y modo
  simulación.
- Resumen final que sirva de acta de la revisión.

**Non-Goals**
- Editar el contenido o el frontmatter (solo el nombre del archivo).
- Detectar duplicados (eso es `deduplicate`) ni normalizar nombres de PDF
  (`rename`).
- Renombrar varios archivos con una sola respuesta.

## Decisions

### Vista del contenido
`_vista_contenido(ruta, lineas)` separa el frontmatter con
`texto.split("---", 2)` (si no hay frontmatter válido muestra el texto
completo) y devuelve las primeras `lineas` con `…` al final si se cortó.
`lineas = max(1, shutil.get_terminal_size().lines - 10)`, reservando 10 líneas
para cabecera, panel y menú. El cuerpo va dentro de un `Panel` (título
`Archivo: <nombre>`) y el menú se imprime fuera para que `Prompt.ask` quede
legible.

### Nombres y validación
`_validar_nombre(nuevo, actual)` devuelve un mensaje de error o `None`:
rechaza vacío, caracteres de `CARACTERES_PELIGROSOS`, y finales en espacio o
`_`; un `.md` final escrito por el usuario se elimina antes de validar; un
nombre igual al actual se informa como error para no confundirlo con "mantener".
El bucle `_pedir_nombre` re-pregunta hasta obtener uno válido.

### Colisión
Si el destino existe se pregunta `¿Sobrescribir? [s/n]` (default `n`). Con `n`
se vuelve a pedir el nombre (decisión aprobada); con `s` se borra el destino y
se renombra. En `--dry-run` nunca se borra ni se renombra: se imprime
`Se renombraría: X → Y`.

### Interactividad
Sin TTY el menú no puede funcionar: `_es_interactivo()` es la primera
comprobación y, si es falsa, se imprime un error rojo y se sale con 2 antes de
leer archivos. No se sugiere `--limit` como remedio porque el menú también
necesita entrada; los tests monkeypatchean `_es_interactivo` a `True`, como en
`deduplicate`.

### Recorrido y contadores
Snapshot ordenado de archivos al inicio (una renombración no altera el orden de
revisión); `--directory` sustituye las dos carpetas por una (inexistente →
`FileNotFoundError` → exit 2) y `--limit n` corta la lista (n < 1 →
`ValueError` → exit 2). Contadores: revisados, mantenidos, cambiados,
modificados, saltados. La opción 5 sale del bucle pero imprime el resumen. Exit
0 en una ejecución normal.

## Risks / Trade-offs

- Sobrescribir elimina un documento: solo ocurre tras confirmación explícita y
  nunca en `--dry-run`.
- Mostrar solo las primeras líneas puede ocultar el final del cuerpo; el corte
  se marca con `…` y no afecta al renombrado.
- En terminales muy bajas, `lineas - 10` podría ser negativo: se fuerza un
  mínimo de 1 línea.

## Migration Plan

Sin migración. Rollback = eliminar el comando y su test; no se modifica ningún
dato salvo los renombrados que el usuario confirme.

## Open Questions

Ninguna.
