# Design: add-enrich-profiles-command

## Context
Los perfiles de autor guardan en `## Referencias` las líneas
`- [Título](ruta_relativa) · N menciones` que produce `generate profile` a
partir de `buscar_menciones`. Esas referencias se congelan en el momento de
generar el perfil. El nuevo comando las recalcula sin LLM a partir del corpus
(`00_inbox/*.md` + `10_docs/*.md`) y de las `variantes` declaradas, y solo
reescribe esa sección.

## Decisions

1. **Módulo puro separado**: `core/generation/enrichment.py` expone
   `contar_referencias(entidad, variantes, documentos)` y
   `aplicar_referencias(texto, referencias, base)`. Ninguna escribe ficheros ni
   llama al LLM; el CLI es el único que persiste.
2. **Un patrón combinado por perfil**: en lugar de sumar conteos por nombre (que
   duplica cuando una variante está contenida en la entidad, p. ej. `Mises`
   dentro de `Ludwig von Mises`), se compilan todas las formas en una sola
   alternancia `(?<!\w)(?:forma1|forma2|…)(?!\w)` construida con la
   normalización compartida (`normalizar_autor` + `_HUECO_AUTOR`), alternativas
   ordenadas de más a menos específica. Un span cubierto por dos nombres se
   cuenta una vez.
3. **Semántica de conteo = `buscar_menciones`**: se cuentan los campos de
   frontmatter que la spec ya define (`titulo`, `resumen`, `tags`, `conceptos`,
   `autor`, `fuentes.titulo`) más el cuerpo, sin tildes ni mayúsculas y con
   límites de palabra. Así los contadores refrescados coinciden con los que
   escribió `generate profile` y no se "corrigen" valores válidos.
4. **Fuente de verdad = frontmatter del perfil**: `entidad` y `variantes` se
   leen de cada `_meta/perfiles/*.md`; un perfil ilegible o sin `entidad` se
   omite con aviso amarillo.
5. **Cuerpo byte a byte**: el texto se parte con `split("---", 2)`; el
   frontmatter crudo se reutiliza tal cual y solo el cuerpo pasa por
   `_reemplazar_referencias` (helpers existentes de `profile_merger`). Las
   líneas de referencia se renderizan con `_enlace` para que sean idénticas a
   las de `generate profile` (título truncado a 60 caracteres, sin punto final).
6. **Clave de referencia = ruta relativa del enlace**: una referencia existente
   se refresca (nunca se duplica); una referencia cuyo documento hoy no tiene
   menciones se conserva con su contador anterior (nunca se borra); las líneas
   que no parsean se mantienen literales después de las ordenadas.
7. **Orden determinista**: conteo desc, luego título asc, luego ruta.
8. **Dry-run por defecto, como `merge-profiles`/`dedup`**: sin cambios → exit 0;
   cambios pendientes → líneas amarillas + hint y exit 1; `--apply` → escritura
   solo de perfiles cuyo texto cambia, resumen verde y exit 0 (idempotente).
9. **Sin configuración**: el comando no lee `config.yaml` ni crea LLM.

## Risks / Trade-offs
- **Recuento distinto al histórico**: si un perfil fue editado a mano y su línea
  de referencia tiene un contador mayor/menor, `--apply` lo refresca al valor
  calculado; es el comportamiento buscado ("actualizar el contador si ha
  cambiado").
- **Variantes amplias**: una variante como un apellido común puede añadir
  documentos donde el autor no es el mismo; la spec hereda el mismo criterio que
  `generate profile` y el curador puede ajustar `variantes` a mano (nunca se
  escriben desde este comando).
- **Corpus grande**: el coste es O(perfiles × documentos) con un regex por
  perfil; aceptable para el tamaño de biblioteca del proyecto, y no hay LLM.
- Los helpers `_referencias`/`_reemplazar_referencias` son privados de
  `profile_merger`; se importan dentro del mismo paquete y no se les cambia el
  comportamiento.
