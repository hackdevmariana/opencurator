# Comandos de OpenCurator

Generado automáticamente desde los docstrings del código. Para cambios, edita `cli/main.py` y regenera con `python scripts/generate_docs.py`.

## `oc analyze-relations`

Propone relaciones tipadas entre documentos usando el LLM.


**Opciones:**

- `--min-confianza` — Confianza mínima de las propuestas (0.0-1.0) [default: 0.7]
- `--output` — Guardar las propuestas en un archivo JSON
- `--candidates` — Analizar solo los pares de _meta/candidates.json
- `--candidates-file` — Ruta personalizada del archivo de candidatos (implica --candidates)

## `oc check-vigencia`

Lista documentos vencidos o caducados sin leer config.yaml ni usar el LLM.


**Opciones:**

- `--dias` — Días sin verificación para considerar vencido
- `--caducados` — Listar solo documentos con caducidad vencida

## `oc checknames`

Revisa y renombra a mano los documentos del proyecto.


**Opciones:**

- `--dry-run` — Mostrar los cambios sin renombrar archivos
- `--directory` — Revisar solo los .md de este directorio
- `--limit` — Revisar solo los primeros N archivos

## `oc dedup`

Detecta PDFs duplicados por similitud de contenido en un directorio.


**Argumentos:**

- `directorio` — Directorio con los PDFs a comparar

**Opciones:**

- `--threshold` — Porcentaje mínimo de similitud, en (0, 100] [default: 85.0]
- `--delete` — Eliminar los duplicados conservando el nombre más limpio

## `oc deduplicate`

Detecta documentos con el mismo hash_cuerpo y elimina los repetidos.


**Opciones:**

- `--remove-oldest` — Eliminar duplicados automáticamente (mantener el más antiguo)
- `--dry-run` — Mostrar qué se eliminaría sin hacerlo

## `oc detect-candidates`

Detecta pares de documentos con señales de relación sin usar el LLM.


**Opciones:**

- `--output` — Ruta del archivo JSON de candidatos

## `oc discover`

Descubre Autores/Obras/Conceptos en Markdown y propone perfiles (copiloto).

Por defecto analiza y muestra una tabla + un script para copiar; nunca
crea perfiles. Con --apply inyecta las entidades en el frontmatter
preservando el cuerpo byte a byte.


**Argumentos:**

- `directorio` — Directorio con archivos Markdown a analizar

**Opciones:**

- `--apply` — Inyectar entidades: en el frontmatter (dry-run por defecto)

## `oc enrich-profiles`

Actualiza las referencias de los perfiles desde el corpus de documentos.


**Opciones:**

- `--apply` — Escribir las referencias actualizadas (dry-run por defecto)

## `oc init`

Crea la estructura de carpetas y un config.yaml básico.


**Argumentos:**

- `ruta` — Directorio del proyecto

## `oc link`

Crea una relación tipada explícita entre dos documentos.


**Argumentos:**

- `origen` — Documento origen (id o nombre de archivo)
- `destino` — Documento destino (id o nombre de archivo)

**Opciones:**

- `--tipo` — Tipo de relación (refuta, apoya, amplia, cita, ...) (requerido)
- `--nota` — Anotación libre sobre la relación

## `oc mcp`

Expone el proyecto como servidor MCP por stdio.


**Argumentos:**

- `ruta` — Ruta al proyecto OpenCurator (por defecto, directorio actual)

## `oc merge-profiles`

Detecta y unifica perfiles de autor duplicados en _meta/perfiles/.


**Opciones:**

- `--apply` — Ejecutar las fusiones (dry-run por defecto)

## `oc normalize`

Limpia saltos de línea artificiales y numeración de páginas.


**Argumentos:**

- `ruta` — Archivo .md o directorio (por defecto 00_inbox y 10_docs)

**Opciones:**

- `--page-numbering` — Solo eliminar la numeración de páginas
- `--line-breaks` — Solo eliminar los saltos de línea artificiales
- `--dry-run` — Mostrar los cambios sin modificar archivos

## `oc note`

Añade una nota a un documento delegando en core.query.


**Argumentos:**

- `documento` — Documento destino (id o nombre de archivo)
- `contenido` — Texto de la nota

**Opciones:**

- `--file` — Leer el contenido de la nota desde un archivo

## `oc remove`

Elimina un documento manteniendo la integridad del grafo.


**Argumentos:**

- `documento` — ID o nombre de archivo del documento

**Opciones:**

- `--cascade` — Purga las relaciones y dependencias entrantes antes de borrar
- `--yes` — No pedir confirmación

## `oc rename`

Limpia nombres de archivo conservando tildes y mayúsculas.

Elimina caracteres peligrosos, cambia espacios por guiones bajos y recorta
'_'/'-' de los extremos. Un directorio procesa solo sus PDFs salvo --all.
Los YAML nunca se tocan y las colisiones reciben un sufijo numérico.


**Argumentos:**

- `ruta` — Archivo o directorio a normalizar

**Opciones:**

- `--all` — Incluir todos los archivos, no solo PDFs
- `--dry-run` — Mostrar los cambios sin aplicarlos
- `--yes` — No pedir confirmación

## `oc rename-pdfs`

Renombra PDFs a Autor__Titulo.pdf usando el LLM local.

Por defecto solo muestra la tabla propuesta; --apply ejecuta los
renombrados sin sobrescribir destinos existentes. Distinto de
`oc rename`, que normaliza nombres sin leer el contenido.


**Argumentos:**

- `directorio` — Directorio con archivos PDF

**Opciones:**

- `--apply` — Ejecutar los renombrados (dry-run por defecto)
- `--model` — Modelo de Ollama (sobrescribe config.yaml)

## `oc review-relations`

Revisa propuestas de relaciones y las convierte en enlaces curados.

Sin LLM ni config.yaml: acepta, guarda como propuesta o rechaza cada
propuesta, registrando el origen "ia" y el estado que decida el curador.


**Argumentos:**

- `ruta` — Archivo JSON de propuestas generado por analyze-relations

## `oc review-works`

Revisa las obras por autor, asigna autores y corrige registrados.


**Opciones:**

- `--author` — Revisar solo un autor (insensible a tildes)
- `--unknown-only` — Mostrar solo obras sin autor
- `--dry-run` — Mostrar las obras sin modificar archivos
- `--export-csv` — Exportar las obras a un CSV

## `oc scan`

Escanea enlaces [[...]] y $...$ y propone entidades para la cola.


**Argumentos:**

- `ruta` — Archivo .md o directorio a escanear

**Opciones:**

- `--tipo` — autor | obra | concepto [default: autor]
- `--apply` — Añadir entidades nuevas a la cola

## `oc search`

Busca documentos con core.query y muestra los resultados.


**Argumentos:**

- `consulta` — Texto a buscar en los documentos

**Opciones:**

- `--campo` — Campo: texto, tags, conceptos o autor [default: texto]
- `--limite` — Máximo de filas a mostrar [default: 20]

## `oc setup`

Genera config.yaml eligiendo el provider de LLM interactivamente.


## `oc split`

Divide un documento largo en capítulos dentro de una carpeta.


**Argumentos:**

- `documento` — ID o nombre del documento

**Opciones:**

- `--llm` — Usar el LLM en lugar de la heurística
- `--pattern` — Regex personalizado (reemplaza los patrones por defecto)
- `--from-index` — Fichero con un título de capítulo por línea
- `--dry-run` — Solo mostrar dónde dividiría
- `--output` — Carpeta de salida en lugar de <id>/

## `oc stats`

Muestra métricas del proyecto sin leer config.yaml ni usar el LLM.


## `oc triage`

Clasifica archivos PDF/MD/TXT con el LLM para revisión previa a la ingesta.

Por defecto muestra una tabla propuesta sin mover nada; --apply crea
triage/<categoria>/ y mueve los archivos. Los errores por archivo se
reportan como Desconocido en triage/errores/ sin abortar el lote.
Con --min-pages/--max-pages filtra por páginas antes del LLM.


**Argumentos:**

- `directorio` — Directorio con archivos a clasificar

**Opciones:**

- `--apply` — Mover los archivos a triage/<categoria>/ (dry-run por defecto)
- `--min-pages` — Mínimo de páginas para pasar el filtro (inclusivo)
- `--max-pages` — Máximo de páginas para pasar el filtro (inclusivo)

## `oc unpack`

Descomprime todos los *.zip del directorio en el mismo sitio.


**Argumentos:**

- `directorio` — Directorio con archivos ZIP

## `oc validate`

Valida todos los documentos Markdown de 00_inbox/ y 10_docs/.


## `oc verify`

Verifica documentos (vigencia) o enriquece drafts/perfiles con fuentes externas.

Sin DOCUMENTO: verifica externamente borradores/perfiles (_meta/queue_drafts, _meta/perfiles).
Con DOCUMENTO: marca vigencia del documento (por id, stem o ruta a un documento gestionado).

En modo externo el progreso por archivo se emite en stderr (TTY: reemplazo en línea;
non-TTY: una línea por evento, sin ANSI). `--quiet` suprime progreso y avisos.


**Argumentos:**

- `documento` — Documento (id, nombre de archivo o ruta) para verificación de vigencia

**Opciones:**

- `--fuente` — URL o referencia textual de la verificación (vigencia)
- `--confianza` — Nivel de confianza: alto, medio o bajo (vigencia) [default: medio]
- `--caduca-en` — Fecha de caducidad (YYYY-MM-DD)
- `--verificador` — Slug del verificador (default: curador)
- `--apply` — Persiste la verificación externa (Wikidata/Wikipedia/Wikiquote)
- `--refresh` — Ignora caché y fuerza re-verificación externa
- `--entity` — Limita la verificación externa a esta entidad
- `--lang` — Idioma de verificación externa (solo 'es' soportado) [default: es]
- `--quiet` — Suprime progreso y avisos (conserva tabla y estado final)


---

# Subcomandos


## `oc export obsidian`

Exporta una copia navegable del vault para Obsidian.


**Opciones:**

- `--output` — Carpeta de salida (por defecto '_export/obsidian').
- `--clean` — Elimina los '*.md' existentes en la salida antes de exportar.

## `oc export profiles`

Exporta perfiles a un paquete .tar.gz compartible.


**Argumentos:**

- `nombres` — Nombres de entidades a exportar

**Opciones:**

- `--all` — Exportar todos los perfiles de _meta/perfiles/
- `--strip-references` — Vaciar la sección de referencias locales en el paquete
- `--output/-o` — Ruta del paquete (por defecto '_export/perfiles.tar.gz').


## `oc generate criterion`

Crea un criterio en 00_inbox/ sin leer config.yaml ni usar el LLM.


**Argumentos:**

- `titulo` — Título del criterio

**Opciones:**

- `--nivel` — Nivel: preferencia, obligacion, restriccion o excepcion (requerido)
- `--ambito` — Ámbito de aplicación (opcional)
- `--descripcion` — Primer párrafo del criterio (opcional)

## `oc generate glossary`

Genera _meta/glosario.md con definiciones y referencias a los documentos.


**Opciones:**

- `--retry-failed` — Regenera solo los términos con placeholder del glosario existente.

## `oc generate profile`

Genera _meta/perfiles/<slug>.md con las menciones de una entidad.


**Argumentos:**

- `nombre_entidad` — Nombre de la entidad a perfilar

**Opciones:**

- `--quick` — Una sola llamada al LLM (para entidades con 1-2 menciones)
- `--force/--standalone` — Crea el esqueleto del perfil sin buscar menciones ni llamar al LLM (útil antes de ingerir los documentos)
- `--skip-existing/--if-missing` — Crea el perfil solo si no existe; si ya existe, no lo toca (sin menciones ni LLM cuando falta)
- `--variantes` — Variantes del nombre separadas por comas (se mergean con las existentes)
- `--auto-variantes` — Genera variantes automáticas del nombre (iniciales, apellido, case)

## `oc generate quotes`

Genera _meta/citas/<slug>.md con citas textuales verificadas.


**Argumentos:**

- `consulta` — Título/id de un libro o un tema a buscar

**Opciones:**

- `--book` — Forzar modo libro
- `--topic` — Forzar modo tema
- `--output` — Ruta del archivo de salida


## `oc import profiles`

Importa perfiles desde un paquete .tar.gz.


**Argumentos:**

- `archivo` — Paquete .tar.gz a importar


## `oc ingest pdf`

Convierte PDF(s), extrae metadatos y guarda los documentos en 00_inbox/.


**Argumentos:**

- `rutas` — Archivos PDF o directorios con PDFs

## `oc ingest url`

Extrae URL(s), extrae metadatos y guarda los documentos en 00_inbox/.


**Argumentos:**

- `ruta` — URL o archivo .txt con una URL por línea


## `oc queue add`

Añade una entidad pendiente a _meta/queue.md.


**Argumentos:**

- `entidad` — Nombre de la entidad a añadir

**Opciones:**

- `--tipo` — autor | obra | concepto [default: autor]
- `--contexto` — Contexto del curador
- `--autor` — Autor de la obra (solo --tipo obra)

## `oc queue clear`

Elimina ítems de la cola según el modo seleccionado.


**Opciones:**

- `--all` — Eliminar todos los ítems
- `--processed` — Eliminar ítems procesado o ya_existe
- `--errors` — Eliminar ítems en error
- `--yes` — Omitir confirmación de --all

## `oc queue list`

Muestra los ítems de la cola con su estado y resultado.


## `oc queue process`

Procesa la cola (dry-run sin LLM/config; --apply genera borradores).


**Opciones:**

- `--apply` — Procesar pendientes con LLM (dry-run por defecto)
- `--no-input` — No pedir entrada: ambigüedad → necesita_clarificación
- `--no-compliance` — Omitir el comentario HTML de cumplimiento

## `oc queue remove`

Elimina el ítem de la cola en el índice indicado.


**Argumentos:**

- `indice` — Índice 1-based mostrado por 'oc queue list'

## `oc queue retype`

Cambia el tipo de un ítem de la cola (sin tocar drafts ni perfiles).


**Argumentos:**

- `indice` — Índice 1-based mostrado por 'oc queue list'

**Opciones:**

- `--tipo` — autor | obra | concepto (requerido)
