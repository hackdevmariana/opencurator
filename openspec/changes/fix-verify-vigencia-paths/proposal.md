# Proposal: `fix-verify-vigencia-paths`

## Intent

`oc verify <argumento>` en modo vigencia resuelve su argumento posicional solo
por `id` exacto o por `stem` dentro de `00_inbox/` y `10_docs/`. Por eso, pasar
una ruta de archivo existente (absoluta o relativa) —p. ej. un draft en
`_meta/queue_drafts/` o un perfil en `_meta/perfiles/`— termina en el error
rojo `No existe el documento '<ruta>'`, un diagnóstico falso: el archivo sí
existe, solo que no es (ni se direcciona como) un documento de vigencia.
El cambio hace que `oc verify` reconozca un argumento que apunta a un archivo
regular existente como **ruta** y distinga tres estados: (1) argumento/ruta
inexistente y sin match por id/stem → error actual preservado; (2) ruta
existente + documento válido de vigencia → aplica vigencia a ese archivo;
(3) ruta existente + NO documento válido de vigencia → error rojo honesto y
accionable (con `--entity "<identidad>"` cuando pueda derivarse). Nunca se
escribe `vigencia:` en drafts/perfiles, nunca se redirige al modo externo y no
se toca la resolución compartida de otros comandos.

## Scope

### In scope
- Modo vigencia de `oc verify` (CLI + resolución core de vigencia): aceptar
  como argumento una ruta a archivo existente (absoluta o relativa) cuando ese
  archivo es un documento de vigencia reconocido; y distinguir "no existe" de
  "existe pero no es documento de vigencia".
- Hint accionable concreto en el caso (3), derivando la identidad desde el
  frontmatter (`entidad`) cuando sea posible y cayendo al stem del archivo.
- Decisión de alcance documentada: solo `oc verify` gana resolución por ruta;
  extenderla a otros comandos `id_o_nombre` queda como candidato futuro
  explícito (ver design D1).
- Tests core+CLI de los 3 estados y regresión de los tests de vigencia
  existentes (sin modificarlos).

### Out of scope
- Modo de verificación externa (`oc verify [--entity|--apply|--dry-run|...]`),
  matching de `--entity`, hook de progreso/`--quiet`, prompts, schemas,
  `mcp_server/`, cache/rate-limit/matching.
- Escribir `vigencia:` en drafts/perfiles (rompería `PerfilDraft extra="forbid"`
  y la revalidación en `core/verification.py`); no se toca `schemas/`.
- Redirigir automáticamente un draft/perfil al modo externo.
- Soporte de rutas en otros comandos (`note`, `link`, `split`, `remove`,
  `quotes`, `stats`, etc.) que usan el resolvedor compartido.
- `--auto-retype` (mejora separada, pospuesta).
- Nuevas dependencias runtime.

## Approach

- Detectar candidatura de ruta en `cli/main.py` (rama vigencia) y/o en una
  resolución de vigencia path-aware en `core/query.py`: un argumento es ruta
  candidata si resuelve a un archivo regular existente (absoluta tal cual;
  relativa contra `Path.cwd()`). La regla de "documento reconocido" reutiliza
  la lógica existente de resolución de vigencia (directorios gestionados
  `00_inbox/` y `10_docs/`, no recursivo, `*.md`, contrato `DocumentoMetadata`)
  en lugar de inventar una tercera definición.
- (2) ruta existente + documento válido → delegar en `actualizar_vigencia`
  sobre ese archivo (mismo comportamiento, cuerpo byte-idéntico). (3) ruta
  existente + no documento válido → error rojo exit 2 con hint (identidad desde
  frontmatter `entidad` si parsea; si no, stem); archivos dentro de
  `00_inbox/10_docs` con frontmatter inválido → error rojo específico sin hint.
  (1) no candidata → resolución actual id/stem intacta.
- Core sigue sin Rich/Typer: lanza `FileNotFoundError`/`ValueError` con el
  texto exacto; la CLI los renderiza en rojo. Sin dependencias nuevas.

## Affected areas

- `cli/main.py` (rama vigencia de `verify()`)
- `core/query.py` (resolución de vigencia path-aware / `actualizar_vigencia`; `_resolver_documento` NO cambia su contrato para los otros 11 llamadores)
- `tests/cli/test_verify.py`, `tests/cli/test_verify_cli.py` (regresión dual-mode)
- `tests/core/test_query.py`
- `openspec/changes/fix-verify-vigencia-paths/` (proposal/design/tasks/deltas)
- `openspec/specs/cli-layer/spec.md` y `openspec/specs/core-query/spec.md` (deltas MODIFIED al aplicar/sync)

## Risks

| Riesgo | Mitigación |
|---|---|
| Shadowing de un `id`/stem por un archivo regular homónimo en cwd | D2 fija una regla de candidatura "path-like" (contiene `/` o termina en `.md`) **y** existente, que elimina el shadowing de IDs y cubre ambos bugs reportados (ambas rutas contienen `/`). Registrado en design. |
| Romper los 11 llamadores de `_resolver_documento` | No se modifica `_resolver_documento`; la resolución por ruta vive solo en la rama de vigencia (helper dedicado o lógica en `actualizar_vigencia`). |
| Escribir `vigencia:` en drafts/perfiles | Prohibido por spec y por test: el caso (3) solo emite error + hint, sin escritura; `PerfilDraft extra="forbid"` se mantiene. |
| Derivar hint de un frontmatter malformado | Extracción defensiva: se intenta leer `entidad` del YAML; cualquier fallo cae al stem. El hint es siempre concreto. |
| Ambigüedad residual `oc verify <ruta-draft> --apply` (routing externo) | Fuera de alcance (D3); se registra como candidato futuro, no se cambia el routing. |

## Rollback plan

Revertir el commit del change. No hay migración de datos ni cambio de
esquemas; el comportamiento vuelve a la resolución solo por id/stem. Los
documentos ya verificados por ruta conservan su `vigencia:` válida (es el mismo
formato).

## Dependencies

- Ninguna nueva. Reutiliza `actualizar_vigencia`/contrato de documento y el
  parseo de frontmatter ya existentes.

## Success criteria

- `oc verify $(pwd)/_meta/queue_drafts/jesus-huerta-de-soto.md` y
  `oc verify _meta/perfiles/friedrich-hayek.md` ya NO dicen "No existe el
  documento"; muestran el error honesto de "no es un documento de vigencia" con
  hint `--entity` y exit 2, sin modificar el archivo.
- `oc verify <ruta-a-00_inbox-o-10_docs-doc-valido>` aplica vigencia (exit 0,
  mensaje verde con `id`, cuerpo byte-idéntico).
- Un argumento inexistente conserva el mensaje `Error: No existe el documento '<arg>'.` (byte-idéntico).
- Los 8 tests vigentes de vigencia (core+CLI) pasan sin modificación; suite
  completa en verde; `openspec validate fix-verify-vigencia-paths --strict` válido.
