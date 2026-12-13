# Design: add-author-normalization-rename-pdfs

## Context
`_meta/perfiles/<slug>.md` se genera con `oc generate profile` y su
frontmatter (`entidad`, `generado`, `obras`) lo define el requisito base
"the profile Markdown MUST use the agreed format" (`core-generation`).
`core/names.py` ya expone `normalizar_autor`, pero compara "para igualdad
semántica" (baja mayúsculas, borra partículas `von/de/del`, iniciales) y no
es lo que este cambio pide: coincidencia exacta case-insensitive sin
tildes. `core/query.py` ya parsea el frontmatter con
`_entidad_frontmatter` (lectura de líneas, sin YAML).

Precondición cumplida: `add-rename-pdfs` está archivado
(`2026-12-12-2026-12-12-add-rename-pdfs`), por lo que `core-extraction` y el
requisito `rename-pdfs` ya existen en `openspec/specs/`.

## Goals / Non-Goals

**Goals:**
- Que `rename-pdfs` solo renombre con autores que encajen con un perfil
  existente → nombres deterministas y canónicos.
- Cero escrituras en la normalización; solo lectura de perfiles.
- Que regenerar un perfil no pierda las `variantes` escritas a mano.

**Non-Goals:**
- Que el LLM genere `variantes` automáticamente (las escribe el curador).
- Modificar `leer_perfil`/`estadisticas`.
- Fuzzy matching entre variantes y autor (coincidencia exacta).
- Cambiar el resto de comportamiento de `generate profile`.

## Decisions

1. **Capability corregida**: el contrato del perfil vive en
   `core-generation` (requisito del frontmatter), no en `documento-schema`
   (que solo trata `DocumentoMetadata` y no tiene ningún requisito de
   perfil). `schemas/perfil.py` no existe y no se crea: los perfiles son
   artefactos Markdown, no documentos.
2. **Clave de comparación**: NFKD → ASCII → minúsculas → espacios
   colapsados (exacto). NO `normalizar_autor` (borraría partículas e
   iniciales y produciría falsos positivos/negativos distintos de los
   pedidos).
3. **Lectura de perfiles**: extraer el bloque `---`...`---` y `yaml.safe_load`
   (PyYAML ya es dependencia); `entidad` debe ser string no vacío, si no el
   perfil se salta; `variantes` opcional, se ignoran entradas que no sean
   strings no vacíos; frontmatter ilegible → se salta ese perfil sin abortar
   el lote. Orden: `sorted(glob("*.md"))`, primera coincidencia gana.
4. **Función**: `normalizar_autor_desde_perfiles(autor, perfiles_dir) ->
   Optional[str]` en `core/extraction/author_normalizer.py`; sin escrituras;
   directorio inexistente → `None` (sin error).
5. **Orden en el CLI**: extracción → normalización → nombre → colisión →
   apply. Si la normalización devuelve `None` → fila
   `⚠️ Autor no normalizado`, `Propuesto` = `-`, nunca se renombra (también
   en `--apply`).
6. **Resumen amarillo** tras la tabla si N > 0 (texto exacto, no afecta al
   exit code):
   `⚠️ N autores no normalizados. Crea perfiles con:`
   `  oc generate profile "Nombre del autor"`
7. **Sin `_meta/perfiles/`** → `None` para todos → todas las filas
   `⚠️ Autor no normalizado` + resumen, exit 0 (mandato explícito: renombrar
   ahora requiere perfiles).
8. **Filas de extracción fallida** (`⚠️ Revisar manualmente`, `⚠️ Sin texto`)
   no llegan a la normalización: se comportan igual que hoy.
9. **Preservación de `variantes` al regenerar** (aprobada): implementada en
   `core/generation/profile.py` — `renderizar_markdown` resuelve el slug
   destino (`DocumentoMetadata.generar_id(entidad)`) y, si el archivo ya
   existe, reutiliza su lista `variantes` en el frontmatter nuevo. Para
   borrar variantes el curador elimina la clave antes de regenerar. Spec en
   `core-generation` (escenario "regeneration preserves variantes"); el
   requisito de CLI no cambia (sigue sobrescribiendo).
10. **Tests existentes**: se les añade fixture de perfil que casee con el
    autor del FakeLLM (mandato del usuario); los tests nuevos cubren el
    estado, el resumen y la preservación.

## Risks / Trade-offs

- **Comportamiento nuevo**: sin perfiles, `rename-pdfs --apply` no renombra
  nada (solo tabla de avisos) — cambio grande respecto al change anterior.
- **Falsos negativos**: formas no listadas (p. ej. `J. A. Schumpeter`)
  quedan bloqueadas → flujo deseado: el curador añade la variante.
- **Primera coincidencia gana** si dos perfiles declaran la misma variante
  (orden alfabético de archivo, determinista).
- **Relectura de perfiles por cada PDF** (aceptable: pocos perfiles).
- **Preservación automática**: regenerar nunca limpia `variantes` por sí
  solo (hay que quitar la clave a mano para eliminarlas).
