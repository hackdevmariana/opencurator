## Context

`core/query.py` ya expone las consultas puras que consumen la CLI
(`validate`, `_documentos_del_proyecto`) y el servidor MCP, entre ellas
`buscar_documentos`. Se necesitan búsqueda y métricas desde la CLI sin
duplicar esa lógica.

## Goals / Non-Goals

**Goals**
- `oc search` y `oc stats` como wrappers delgados sobre `core.query`.
- `estadisticas(base)` pura, determinista, sin config.yaml ni LLM.
- Cobertura de tests en CLI y core, y docs de los dos comandos.

**Non-Goals**
- Nueva herramienta MCP o cambios en `mcp_server/` (el MCP ya tiene
  `search_documents`).
- Filtros avanzados de búsqueda, exportación JSON o `--format`.
- Agrupar conceptos/tags por slug (ya son slugs en el frontmatter).

## Decisions

### `Estadisticas` como dataclass frozen
Campos: `total`, `por_directorio`, `por_estado`, `por_tipo` (dicts),
`autores`, `conceptos`, `tags` (secuencias de `(valor, conteo)` ordenadas),
`glosario: GlosarioEstadisticas | None`, `perfiles: int`.
`por_directorio` siempre incluye las claves `00_inbox` y `10_docs` (0 si
vacías); `por_estado` y `por_tipo` solo con valores observados.

### Autores agrupados con `normalizar_autor`
- Clave de agrupación: `normalizar_autor` de `core.names` (mismo criterio que
  la resolución de perfiles), de modo que «Murray N. Rothbard» y «Murray
  Rothbard» son un solo grupo.
- Conteo: nº de documentos del grupo (cada documento cuenta una vez, aunque
  repita formas).
- Etiqueta mostrada: la forma original más frecuente entre los documentos
  (mismo criterio que `_forma_mas_frecuente` del glosario con los conceptos);
  en empate de frecuencia, la primera aparición en orden de rutas
  (`00_inbox/` alfabético, luego `10_docs/` alfabético).
- Orden del top: conteo descendente, luego etiqueta ascendente.

### Conceptos y tags sin agrupación
Se cuentan tal como aparecen en el frontmatter (ya son slugs); cada valor
cuenta una vez por documento.

### Glosario ausente = `None`, no excepción
`estadisticas` devuelve `glosario=None` cuando falta `_meta/glosario.md`; el
aviso amarillo lo imprime la CLI (core no imprime nada). El placeholder se
cuenta comparando con `_(definición no disponible)_`.

### Errores en la CLI
- `--campo` inválido: se propaga el `ValueError` de `buscar_documentos`;
  `_manejar_errores` lo pinta en rojo con exit 2 (sin validación previa).
- `--limite < 1`: `ValueError` local con el mensaje
  `--limite debe ser 1 o mayor.` (mismo patrón que `checknames --limit`).
- Sin proyecto: `FileNotFoundError` de `rutas_documentos` → exit 2 con el
  mensaje habitual de `oc init`.

### `oc stats` no toca `config.yaml`
Sin `load_config` ni `crear_llm`: funciona en cualquier clon sin LLM.

### Cadenas fijadas para tests
- `Coincidencias: N`, `(sin coincidencias)`.
- `Aviso: no existe '_meta/glosario.md'; se omite el bloque del glosario.`
- Paneles: `Documentos`, `Autores`, `Conceptos y tags`, `Glosario y perfiles`.
- Líneas del glosario/perfiles: `Términos: N`,
  `Definiciones placeholder: M`, `Perfiles: P`.

## Risks / Trade-offs

- El snippet de `search` puede ser ancho en terminales estrechos; se muestra
  tal cual como exige la especificación (Rich ajusta la celda).
- El delta MODIFIED de core-query es largo porque el archivado reemplaza el
  bloque entero: se copia el requirement actual literalmente y se añade lo
  nuevo.
- `estadisticas` llama a `leer_metadatos` por documento (resuelve por id);
  coste aceptable al ser O(n²) en ficheros, sin cambio de comportamiento.
