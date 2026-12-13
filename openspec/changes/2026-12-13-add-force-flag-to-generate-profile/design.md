# Design: add-force-flag-to-generate-profile

## Context
`generate profile` hoy falla con exit 2 si ninguna mención coincide, exige
proyecto inicializado (`rutas_documentos` lanza `FileNotFoundError` → exit 2
sugiriendo `oc init`) y llama al LLM vía `load_config`/`crear_llm`.
`renderizar_markdown` ya produce el formato completo y ya preserva/fusiona
`variantes`.

## Decisions

1. **Nombre**: `--force` con alias `--standalone` (misma opción Typer).
2. **Proyecto obligatorio (aprobado)**: con `--force` se sigue validando
   init — se llama a `_documentos_del_proyecto()` solo para validar (propaga
   el error → exit 2 con `oc init`) y el resultado se descarta. Mantiene el
   invariante AGENTS.
3. **Sin LLM ni config**: la rama `--force` no ejecuta `load_config` ni
   `crear_llm` → funciona sin `oc setup`; el fallo de config no aplica.
4. **Cuerpo (aprobado)**: esqueleto conforme al formato — frontmatter
   (`entidad`, `generado`, `obras: []`), `# Perfil: <entidad>`, línea
   `Generado automáticamente el …` y las 4 secciones con
   `_(no disponible)_`; `## Referencias` sin entradas. Se logra pasando
   `secciones = {clave: None}` y `menciones = []` a `renderizar_markdown`
   (sin código de render nuevo).
5. **Variantes**: se calculan igual que hoy y se pasan como
   `variantes_nuevas`; un perfil existente se sobrescribe preservando sus
   `variantes`.
6. **Resumen exacto**: `Perfil: <entidad> · Perfil creado en modo standalone
   (sin documentos ingeridos) · <ruta>` (reemplaza el recuento de menciones).
7. **`--quick` con `--force`**: sin efecto (no hay LLM); no es error.
8. **`--force` gana sobre menciones**: si la entidad sí coincide, se escribe
   igual el esqueleto standalone.
9. **Exit codes**: 0 en éxito; 2 si el slug es inválido (se valida ANTES de
   tocar el fs, igual que hoy) o el proyecto no está inicializado. El exit 1
   de secciones fallidas no aplica (no hay secciones).
10. **Spec**: solo `cli-layer` (MODIFIED); no hay lógica de negocio nueva en
    `core/`.

## Risks / Trade-offs
- Dos cambios modificaban el mismo requisito → `add-profile-variants-flag`
  se archivó antes de crear este change.
- El esqueleto tiene placeholders hasta que se ingiera el documento y se
  regenere el perfil — comportamiento deseado.
- `--force` + `--variantes ""` se comporta como sin flag de variantes (regla
  ya existente).
