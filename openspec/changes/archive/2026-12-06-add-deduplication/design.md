## Context

`combinar_obras` ya evita duplicados por slug, pero dos títulos del mismo libro
en idiomas distintos producen slugs distintos y sobreviven ambos. Por otro lado,
la ingesta calcula `hash_cuerpo` (SHA-256 del cuerpo) y nada detecta que dos
documentos del proyecto comparten exactamente el mismo cuerpo.

## Goals / Non-Goals

**Goals**
- Colapsar traducciones de una misma obra en la sección `Obras mencionadas`
  usando el LLM, conservando la entrada de metadatos como canónica.
- Ofrecer `oc deduplicate` con selección interactiva, automatización
  (`--remove-oldest`) y simulación (`--dry-run`).
- Mantener el perfil exitoso aunque la deduplicación cosmética falle.

**Non-Goals**
- Fusionar documentos (solo eliminar duplicados exactos por `hash_cuerpo`).
- Detectar duplicados por similitud de contenido o por título.
- Añadir dependencias interactivas (`readchar`/`questionary`).
- Cambiar el formato del perfil o el significado de los exit codes existentes.

## Decisions

### Umbral de 5 obras y llamada única
`MIN_OBRAS_DEDUP = 5`: por debajo del umbral el coste de una llamada no compensa
y se devuelve la lista tal cual. Con 5 o más se hace una sola llamada extra
(después de la tercera, nunca dentro de la barra de progreso de 3 secciones).
Así los dobles de test existentes, con listas de 1-2 obras, no reciben llamadas
adicionales.

### Prompt y parseo
`prompt_deduplicar_obras` enumera las obras (`1. …`) y pide
`{"duplicados": [["título1", "título2"], …]}`, `{"duplicados": []}` si no hay
ninguno y «Responde ÚNICAMENTE en español». La respuesta se parsea con
`_parsear_json` (acepta fences ```json). Los títulos de los pares se comparan
con `slugificar` para tolerar mayúsculas y tildes; un par con títulos que no
están en la lista se ignora.

### Unión de pares y preferencia de origen
Los pares se tratan como aristas y se agrupan con union-find, de modo que una
cadena A~B, B~C elimina B y C aunque el LLM no haya emitido A~C. En cada grupo
se conserva la primera entrada con `origen: metadatos`; si no hay ninguna, la
primera en el orden original. El resto se elimina y el orden original se
preserva.

### Fallo no fatal
`deduplicar_obras` captura cualquier excepción (LLM o JSON) y devuelve la lista
original. Como el core es puro (sin Rich), acepta un callback opcional
`on_aviso: Callable[[str], None]` que `generar_secciones` reenvía y el CLI
convierte en `[yellow]Aviso:[/yellow] No se pudieron deduplicar las obras
automáticamente.` Sin callback no se imprime nada. En ningún caso se añade a
`fallos` ni cambia el exit code.

### Selección interactiva sin RadioList
Rich 15.0.0 no expone `rich.radiolist` (el módulo no existe), así que la
selección se implementa con un `Panel` que lista `[1] nombre · Creado: fecha ·
Título: "…"` y `rich.prompt.Prompt.ask("¿Qué archivo conservar?",
choices=["1", …])`. Es testable con `CliRunner(input="2\n")`.

### Detección de TTY
La decisión se encapsula en `_es_interactivo()` (devuelve
`sys.stdin.isatty()`), monkeypatcheable en tests. Sin TTY y sin
`--remove-oldest`, se fuerza `remove_oldest = True`. `--dry-run` tiene
precedencia sobre cualquier borrado.

### Agrupación y archivos inválidos
`agrupar_por_hash` usa `_documentos_del_proyecto()` (00_inbox y 10_docs) y
`DocumentoMetadata.desde_markdown`. Un documento sin frontmatter válido o sin
`hash_cuerpo` se omite con aviso amarillo y no aborta (mismo patrón que
`generate profile`). Los grupos con un solo archivo no se muestran.

## Risks / Trade-offs

- El LLM puede marcar como traducciones obras distintas del mismo autor; el
  usuario ve el resultado en el perfil y puede regenerarlo.
- Borrar archivos es irreversible: `--dry-run` y la confirmación por grupo
  existen para evitarlo; el archivo elegido nunca se toca.
- El exit 1 de `--dry-run` con duplicados sigue la tabla de códigos acordada
  (permite usar el comando como comprobación en scripts).

## Migration Plan

Sin migración. Rollback = revertir los cambios de `profile.py`/`main.py` y el
test nuevo; no se alteran datos existentes salvo lo que el usuario borre
explícitamente con `deduplicate`.

## Open Questions

Ninguna.
