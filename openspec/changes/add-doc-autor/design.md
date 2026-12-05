## Context

`DocumentoMetadata` define hoy `tags`, `resumen` y `conceptos` como metadatos
semánticos propuestos por el LLM, pero no `autor`. `FuenteItem` ya modela
`autor: Optional[List[str]]`, y algunos tipos de fuente (libro, capítulo,
artículo) lo exigen; para `pdf`/`url` queda opcional. El autor extraído del
texto debe poder vivir a nivel de documento y, cuando falte en la fuente,
completar la bibliografía de la fuente original.

## Goals / Non-Goals

**Goals**
- `DocumentoMetadata.autor` opcional (default `None`) con round-trip por
  frontmatter, sin romper documentos existentes.
- El prompt solicita `autor` y el core lo valida/coacciona de forma robusta.
- `ensamblar_documento` propaga el autor a raíz y a `fuentes[0].autor` sin
  sobreescribir un autor ya presente.

**Non-Goals**
- Normalizar autores a slugs: son nombres de presentación (no slugs).
- Migrar documentos existentes: `to_frontmatter` omite `None`, así que no hay
  cambios en archivos ya guardados.

## Decisions

### Campo raíz opcional, no obligatorio
`autor: Optional[List[str]] = None` en Classification. Un LLM que no identifique
autor no debe romper la ingesta; la ausencia se representa con `None` y el campo
se omite del YAML (`exclude_none=True`).

### Validación estricta en el esquema, tolerante en la frontera del LLM
El esquema rechaza un string (`List[str]` en Pydantic v2) con `ValidationError`;
en `extraer_metadatos` se coacciona `"Hayek"` → `["Hayek"]` antes de ensamblar,
porque los modelos pequeños devuelven a veces un escalar. `[]` se conserva como
lista vacía ("no hay autor identificable").

### `autor` no es una clave semántica obligatoria
`_CLAVES_SEMANTICAS` sigue siendo `("titulo", "tags", "resumen", "conceptos")`;
`autor` se valida aparte solo si está presente. Así se mantiene compatibilidad
con respuestas de LLM antiguas y con los tests existentes.

### Espejo en la fuente original, sin sobreescribir
`ensamblar_documento` copia el autor a `fuentes[0].autor` solo cuando ese campo
está vacío. Un `fuente_original` que ya trae autor (p. ej. un libro) conserva el
suyo. El dict de la fuente se copia antes de mutarlo para no alterar la entrada
del llamante.

## Risks / Trade-offs

- Un autor inventado por el LLM termina tanto en raíz como en la fuente; es
  aceptable porque ambos son metadatos propuestos en estado `borrador`.
- Duplicación raíz/fuente: se acepta por decisión de producto (bibliografía
  completa a nivel de fuente y autor consultable a nivel de documento).
