# Design: add-profile-packaging

## Context
`export_app` ya existe con `obsidian`; `profile_merger` aporta
`mergear_variantes`/`_leer_perfil`/`SECCION_REFERENCIAS`; `generar_id` resuelve
entidad → slug. No hay changes abiertos (todo archivado y mergeado en la base).

## Decisions

1. **Paquete**: `.tar.gz` con entradas planas en la raíz: `manifest.json`
   (`formato`, `version: 1`, `fecha_creacion` ISO-8601 UTC, `perfiles` lista de
   `{archivo, entidad}`) + un `<slug>.md` por perfil. `formato`/`version`
   permiten rechazar paquetes ajenos en el futuro.
2. **`--strip-references`**: helper puro `sin_referencias(texto)` que localiza
   `## Referencias` (heading → siguiente `## ` o EOF) y reemplaza el cuerpo por
   `_(Las referencias se generarán al ejecutar oc enrich-profiles en esta wiki)_`.
   Heading y resto byte a byte. Si no hay sección, se deja tal cual.
3. **Selección all-or-nothing**: nombres y `--all` son excluyentes; ninguno →
   rojo exit 2. Cada nombre: `generar_id(nombre)` → `<slug>.md`; si falta,
   escaneo de `entidad` (casefold) entre `_meta/perfiles/*.md`. Cualquier nombre
   sin resolver → rojo `Error: No se encontró el perfil '<nombre>'.` exit 2 sin
   crear el paquete.
4. **Salida**: `_export/perfiles.tar.gz` por defecto, `--output/-o` lo cambia;
   se crean los parents; `--all` sin perfiles → amarillo
   `No hay perfiles para exportar` exit 0 sin crear el paquete.
5. **Import all-or-nothing**: primero se lee y valida TODO (manifest presente y
   bien formado, entradas seguras, `.md` parseables con `entidad`); solo después
   se escribe. Sin init → rojo `oc init` exit 2.
6. **Merge de import**: los existentes NO se sobrescriben: `variantes` con
   `mergear_variantes(local, entrante)` (ganan las locales), `obras` unión por
   `slugificar(titulo)` con la local ganando; el cuerpo local (incluida su
   `## Referencias`) queda byte a byte — las referencias entrantes NO se importan
   (difiere de `fusionar_perfiles`, donde ambas son locales). Idéntico → no se
   reescribe.
7. **Seguridad**: solo `manifest.json` y `*.md`; rutas relativas sin `..`,
   sin absolutas, sin symlinks, sin duplicados; el manifest debe corresponderse
   uno a uno con los `.md`. Se rechaza con `ValueError` (→ rojo exit 2).
8. **Sin LLM**: ningún comando toca `load_config` ni `crear_llm`.
9. **Exit codes**: 0 éxito/vacío (amarillo); 2 init ausente, selección inválida,
   nombre inexistente, paquete inválido.
10. **Core designado**: `empaquetar_perfiles`/`desempaquetar_perfiles` son las
    funciones de escritura designadas del módulo; devuelven dataclasses
    congeladas (`PaqueteExportado`, `ResultadoImportacion`). El CLI delega.
11. **Spec**: 2 ADDED en `cli-layer` + 1 ADDED en `core-generation`; sin
    MODIFIED (no se toca ningún requisito existente).

## Risks / Trade-offs
- `fusionar_perfiles` une referencias y este merge no: es intencional (las
  referencias son locales); documentado en el requisito.
- Paquete con `--strip-references` pierde referencias exportadas: el destino
  las regenera con `oc enrich-profiles` (placeholder lo indica).
- Nombre fijo de salida sobrescribe el paquete anterior: regenerable y
  predecible para tests; `--output` para versionar.
