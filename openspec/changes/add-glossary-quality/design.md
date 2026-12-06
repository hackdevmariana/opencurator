## Context

`renderizar_markdown` siempre ha usado `entrada.termino` (la forma más frecuente)
como encabezado y `entrada.clave` (slug) solo para agrupar. El problema es
anterior: `extraer_metadatos` aplica `slugificar` a `conceptos`, así que el
frontmatter guarda `accion-humana` y la forma legible se pierde en la ingesta.
En paralelo, Qwen 2.5 devuelve de vez en cuando definiciones en chino.

## Goals / Non-Goals

**Goals**
- Conservar la forma original de `conceptos` para que el glosario muestre
  encabezados con tildes y mayúsculas reales.
- Forzar el idioma español en las definiciones y rechazar salidas en CJK.
- Mantener la agrupación insensible a mayúsculas/tildes vía slug clave.

**Non-Goals**
- Re-ingerir o migrar documentos existentes (conservan slugs hasta repetir la
  ingesta); no se añade fallback de presentación sin acentos.
- Aplicar la validación CJK a `generate profile` (solo glosario).
- Cambiar el esquema, el formato del glosario o el comportamiento de `tags`.

## Decisions

### `conceptos` crudos, `tags` slug
Solo `conceptos` alimenta los encabezados del glosario, así que se guardan tal
cual llegan del LLM (tras `strip`), descartando únicamente los valores que no
producen slug (p. ej. `"???"`). `tags` sigue slugificado: es vocabulario
controlado y ningún consumidor lo muestra. `agrupar_conceptos` ya calcula
`clave = slugificar(concepto)`, de modo que la agrupación y las variantes
siguen siendo correctas para formas crudas. `parsear_glosario` también slugifica
el encabezado, así que `--retry-failed` funciona sin cambios.

### Prompt solo en español
Se añade a `prompt_definicion` la instrucción: «Responde ÚNICAMENTE en español.
No uses otros idiomas bajo ninguna circunstancia.»

### Rechazo CJK en el punto de aceptación
`_contiene_cjk` detecta hanzi (U+4E00–U+9FFF y extensión A U+3400–U+4DBF),
hiragana/katakana (U+3040–U+30FF) y hangul (U+AC00–U+D7AF). La comprobación se
hace tras limpiar la respuesta final (después del posible reintento por longitud
corta): si hay CJK se lanza `ValueError`, se usa el placeholder y se registra el
fallo. No se añade un reintento específico por idioma.

## Risks / Trade-offs

- Los 43 documentos ya ingeridos guardan slugs en `conceptos`: sus encabezados
  seguirán siendo slug hasta re-ingerir. Es un coste conocido y aceptado al
  descartar el fallback de presentación sin acentos.
- Guardar `conceptos` crudos puede producir claves internas largas en títulos
  extensos; no afecta a IDs ni a límites del esquema.
- El rechazo CJK es por rango de caracteres: un término legítimamente en CJK
  (nombre propio) también se rechazaría; el glosario es en español por diseño.
