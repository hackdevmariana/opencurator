# Design: add-merge-profiles-command

## Context
Los perfiles de `_meta/perfiles/<slug>.md` se generan con
`oc generate profile`, que deriva el slug de la entidad con
`DocumentoMetadata.generar_id`. Si el curador escribe la entidad de dos formas
distintas (`Mises`, `Ludwig von Mises`) se crean dos archivos para la misma
persona. `oc deduplicate` no cubre `_meta/perfiles/`.

El formato de perfil está fijado por la spec de core-generation: frontmatter
`entidad`, `generado`, `obras` (con `titulo`/`origen`), opcional `variantes`;
cuerpo con `# Perfil:`, la línea de generación y las secciones `## Resumen`,
`## Ideas clave / Contribuciones`, `## Obras mencionadas` y `## Referencias`
(la última).

## Decisions

1. **Normalización**: se reutiliza `core.names.normalizar_autor` (NFKD,
   minúsculas, sin tildes, sin iniciales medias ni partículas `von`/`de`/…),
   la misma lógica que usa rename-pdfs y `leer_perfil`. No se usa
   `normalizar_nombre` de `oc rename`, que conserva tildes y mayúsculas.
2. **Regla de duplicado**: dos perfiles son duplicados si la entidad
   normalizada de uno coincide con la entidad normalizada o alguna variante
   normalizada del otro, en cualquiera de los dos sentidos. Los grupos son
   componentes conexas en orden determinista (glob ordenado).
3. **Perfil primario**: el del slug más largo (más específico). En caso de
   empate, el que tenga más contenido en el cuerpo. `mises.md` vs
   `ludwig-von-mises.md` conserva `ludwig-von-mises.md`.
4. **Variantes**: unión con `mergear_variantes` (spec existente de variantes):
   sin duplicados case-insensitive, gana la forma existente del primario,
   orden estable.
5. **Obras**: unión deduplicada por `slugificar(titulo)`; en colisión se
   conserva la entrada del primario (con su `origen`).
6. **Cuerpo**: las secciones del primario se conservan byte a byte. La única
   sección que cambia es `## Referencias`, que combina las referencias del
   primario con las del secundario que no estén ya (dedup por enlace). Es una
   operación de fusión, no una reescritura de frontmatter.
7. **Entidad y generado**: se conservan los del primario. No se usa reloj en
   core: la fusión es determinista.
8. **Seguridad**: dry-run por defecto con hint `Para aplicar:
   oc merge-profiles --apply` (patrón de `rename-pdfs`); `--apply` no pide
   confirmación y ejecuta fusión y borrado.
9. **CLI delgada**: toda la lógica vive en
   `core/generation/profile_merger.py`; el CLI valida el proyecto, renderiza la
   tabla, escribe el primario y borra los secundarios.
10. **Sin LLM ni `config.yaml`**: la fusión no consume modelos.
11. **Exit codes**: dry-run con fusiones propuestas → 1 (consistente con
    `deduplicate` y `dedup`); sin duplicados, `--apply` correcto o directorio
    de perfiles vacío → 0; `_meta/` ausente → rojo sugiriendo `oc init`, exit 2.
    Un perfil con frontmatter roto o sin `entidad` se omite con aviso amarillo
    y la detección continúa.
12. **Escritura por grupo**: primero se escribe el primario fusionado y
    después se borran los secundarios; si la escritura falla, `_manejar_errores`
    sale con exit 2 y ningún secundario se elimina. Resumen final
    `Fusiones aplicadas: N · Archivos eliminados: M`.

## Risks / Trade-offs
- El cuerpo no se fusiona con LLM (decisión de curación rápida): se pierden las
  secciones del secundario salvo sus referencias. Es intencionado; el curador
  puede editar a mano el primario.
- La detección depende de `variantes`: dos entidades sin variantes que solo se
  parecen por apellido (`Mises` vs `Ludwig von Mises`) se detectan porque
  `generar_variantes_automaticas` incluye el apellido solo; perfiles antiguos
  sin `variantes` pueden requerir regenerarlos.
- Si la escritura del primario tiene éxito y falla un borrado posterior, el
  primario ya contiene la fusión y el secundario sigue en disco; reejecutar
  `--apply` es idempotente.
