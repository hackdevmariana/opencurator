# Comandos de OpenCurator

Generado automáticamente desde los docstrings del código. Para cambios, edita `cli/main.py` y regenera con `python scripts/generate_docs.py`.

## `oc analyze-relations`

Propone relaciones tipadas entre documentos usando el LLM.


## `oc check-vigencia`

Lista documentos vencidos o caducados sin leer config.yaml ni usar el LLM.


## `oc checknames`

Revisa y renombra a mano los documentos del proyecto.


## `oc dedup`

Detecta PDFs duplicados por similitud de contenido en un directorio.


## `oc deduplicate`

Detecta documentos con el mismo hash_cuerpo y elimina los repetidos.


## `oc detect-candidates`

Detecta pares de documentos con señales de relación sin usar el LLM.


## `oc discover`

Descubre Autores/Obras/Conceptos en Markdown y propone perfiles (copiloto).

Por defecto analiza y muestra una tabla + un script para copiar; nunca
crea perfiles. Con --apply inyecta las entidades en el frontmatter
preservando el cuerpo byte a byte.


## `oc enrich-profiles`

Actualiza las referencias de los perfiles desde el corpus de documentos.


## `oc export`

Exportar el vault a otros formatos.


## `oc generate`

Generar artefactos curados en _meta/


## `oc import`

Importar artefactos compartidos a la wiki.


## `oc ingest`

Ingerir fuentes externas (PDF o URL)


## `oc init`

Crea la estructura de carpetas y un config.yaml básico.


## `oc link`

Crea una relación tipada explícita entre dos documentos.


## `oc mcp`

Expone el proyecto como servidor MCP por stdio.


## `oc merge-profiles`

Detecta y unifica perfiles de autor duplicados en _meta/perfiles/.


## `oc normalize`

Limpia saltos de línea artificiales y numeración de páginas.


## `oc note`

Añade una nota a un documento delegando en core.query.


## `oc queue`

Gestionar la cola de intenciones (_meta/queue.md).


## `oc remove`

Elimina un documento manteniendo la integridad del grafo.


## `oc rename`

Limpia nombres de archivo conservando tildes y mayúsculas.

Elimina caracteres peligrosos, cambia espacios por guiones bajos y recorta
'_'/'-' de los extremos. Un directorio procesa solo sus PDFs salvo --all.
Los YAML nunca se tocan y las colisiones reciben un sufijo numérico.


## `oc rename-pdfs`

Renombra PDFs a Autor__Titulo.pdf usando el LLM local.

Por defecto solo muestra la tabla propuesta; --apply ejecuta los
renombrados sin sobrescribir destinos existentes. Distinto de
`oc rename`, que normaliza nombres sin leer el contenido.


## `oc review-relations`

Revisa propuestas de relaciones y las convierte en enlaces curados.

Sin LLM ni config.yaml: acepta, guarda como propuesta o rechaza cada
propuesta, registrando el origen "ia" y el estado que decida el curador.


## `oc review-works`

Revisa las obras por autor, asigna autores y corrige registrados.


## `oc search`

Busca documentos con core.query y muestra los resultados.


## `oc setup`

Genera config.yaml eligiendo el provider de LLM interactivamente.


## `oc split`

Divide un documento largo en capítulos dentro de una carpeta.


## `oc stats`

Muestra métricas del proyecto sin leer config.yaml ni usar el LLM.


## `oc triage`

Clasifica archivos PDF/MD/TXT con el LLM para revisión previa a la ingesta.

Por defecto muestra una tabla propuesta sin mover nada; --apply crea
triage/<categoria>/ y mueve los archivos. Los errores por archivo se
reportan como Desconocido en triage/errores/ sin abortar el lote.
Con --min-pages/--max-pages filtra por páginas antes del LLM.


## `oc unpack`

Descomprime todos los *.zip del directorio en el mismo sitio.


## `oc validate`

Valida todos los documentos Markdown de 00_inbox/ y 10_docs/.


## `oc verify`

Marca un documento como verificado con trazabilidad, sin usar el LLM.



---

# Subcomandos
