## Context

Los documentos se ensamblan con `---` de frontmatter y un cuerpo Markdown que
empieza con un título `#`. En la ingesta, `hash_cuerpo` se calcula con
`DocumentoMetadata.calcular_hash` (`sha256(texto.strip())` + prefijo
`sha256:`). Cualquier limpieza debe aplicarse **solo al cuerpo** y reutilizar
ese mismo cálculo para que el hash siga siendo comparable con el de la
ingesta y con `oc deduplicate`.

## Goals / Non-Goals

**Goals**
- Quitar del cuerpo saltos de línea artificiales, cortes por guión y líneas de
  paginación, conservando la estructura Markdown y los bloques de código.
- Mantener `hash_cuerpo` coherente con el cuerpo escrito.
- Revisar antes de escribir (`--dry-run` con diff) y poder limitar el tipo de
  limpieza.

**Non-Goals**
- Corregir erratas, reflow de párrafos completo ni reescritura con LLM.
- Tocar el frontmatter más allá de `hash_cuerpo` (título, tags, id, etc.).
- Renombrar archivos (eso es `checknames`) o eliminar duplicados
  (`deduplicate`).

## Decisions

### Solo se limpia el cuerpo
`normalize` separa con `texto.split("---", 2)`; si no hay frontmatter válido
avisa `Omitido:` y salta el archivo. El cuerpo se pasa por `limpiar_contenido`
y se reconstruye como `partes[0] + "---" + partes[1] + "---" + partes[2]` (sin
stripear el cuerpo al escribir), para no pegar el cuerpo al cierre del
frontmatter ni perder los saltos que lo separan.

### Limpieza compuesta
`core/cleaning.py` expone helpers privados:
- `_eliminar_paginacion(texto)`: elimina líneas que solo contienen dígitos y
  colapsa saltos triples y espacios múltiples.
- `_unir_lineas(texto)`: une `-\n` + minúscula (quita el guión), `-\n` +
  mayúscula (conserva el guión: apellidos compuestos) y líneas normales
  cortadas, luego colapsa espacios/saltos.
- `limpiar_contenido(texto)` = `_unir_lineas(_eliminar_paginacion(texto))`.

Los flags eligen el subconjunto: `--page-numbering` → solo
`_eliminar_paginacion`; `--line-breaks` → solo `_unir_lineas`; ninguno o
ambos → los dos. El colapso de espacios/saltos va en ambos helpers porque
quitar líneas de página deja huecos y unir líneas deja espacios dobles.

### Regla 3 blindada
La unión de líneas normales NO ocurre cuando la línea siguiente empieza un
bloque Markdown (`#`, `-`, `*`, `+`, `>`, `|`, backtick, `N.`, `N)`), ni
cuando la anterior termina en `\` o dos espacios. Sin esto, un título o un
ítem de lista se pegaría al párrafo anterior.

### Código intacto
El texto se parte en tramos separados por vallas ```; las reglas de
espacios/saltos solo se aplican a los tramos normales. Dentro de un bloque de
código el contenido queda byte a byte.

### Hash y reconstrucción
`actualizar_hash_cuerpo(ruta)` lee el archivo, separa con `split("---", 2)`,
calcula `DocumentoMetadata.calcular_hash(partes[2].strip())`, sustituye la
línea `hash_cuerpo:` del bloque con `re.sub(r"(?m)^hash_cuerpo:.*$", ...)` y
reescribe el archivo completo. Devuelve si hubo frontmatter válido.

### CLI
`oc normalize [ruta]`: `ruta` opcional (archivo o directorio); sin argumento
usa `_documentos_del_proyecto()`. Ruta inexistente → `FileNotFoundError` → exit
2 vía `_manejar_errores`. Snapshot ordenado de archivos al inicio. Por cada
archivo: leer, limpiar el cuerpo, comparar; si cambió y `--dry-run`, imprimir
`Se normalizaría: <archivo>` con `difflib.unified_diff` del cuerpo en un
`Panel`; si cambió en modo normal, escribir y actualizar el hash. Resumen
`Archivos procesados: N · Modificados: M`, exit 0. Sin prompts, no depende de
TTY.

## Risks / Trade-offs

- Unir líneas puede fusionar párrafos separados por un salto simple; es el
  comportamiento buscado y `--dry-run` permite revisarlo antes.
- Reescribir el archivo cambia el hash, así que grupos de `deduplicate`
  calculados antes dejan de coincidir: es correcto, el cuerpo cambió.
- Los tramos se dividen por vallas ```; código indentado sin vallas no está
  protegido (limitación conocida, documentada en `--help`).

## Migration Plan

Sin migración. Rollback = eliminar comando y módulo; los archivos solo cambian
si el usuario ejecuta sin `--dry-run`, y el contenido original queda en el
historial de git si el proyecto lo usa.

## Open Questions

Ninguna.
