## 1. Core (resolución de vigencia path-aware)

- [x] 1.1 Añadir en `core/query.py` la detección de "path candidate" (D2: path-like = contiene separador de ruta o termina en `.md` case-insensitive, Y resuelve a archivo regular existente; absoluto tal cual, relativo contra `Path.cwd()`; symlinks seguidos; directorios/symlinks rotos/no-path-like NO son candidatos) y la extracción defensiva de identidad para el hint (`entidad` string no vacía del frontmatter YAML si parsea a mapping; si no, stem). Mantener core sin Rich/Typer.
- [x] 1.2 Implementar la resolución de vigencia path-aware reutilizando la regla existente (D7): reconocido solo si `*.md` directamente dentro de `base/00_inbox/` o `base/10_docs/` (no recursivo) Y frontmatter parsea como `DocumentoMetadata`. No inventar tercera definición. Integrarlo en `actualizar_vigencia` (o helper interno usado solo por vigencia) SIN cambiar la firma/contrato de `_resolver_documento` (D1).
- [x] 1.3 Implementar los 3 resultados en core (D6/D8): (2) candidato reconocido → actualizar vigencia en ese archivo (mismo comportamiento, cuerpo byte-idéntico, solo ese archivo); (3a) candidato dentro de 00_inbox/10_docs con frontmatter inválido → `FileNotFoundError("'<arg>' existe pero su frontmatter no es un documento válido.")` sin escribir; (3b) candidato existente no reconocido → `FileNotFoundError` con `E_NOTDOC` + hint concreto `... Para verificarlo usa: oc verify --entity \"<identidad>\"` (o sin hint si no hay identidad, aunque con stem siempre la hay); (1) no candidato sin match id/stem → `FileNotFoundError("No existe el documento '<arg>'.")` byte-idéntico al actual. Nunca escribir `vigencia:` en drafts/perfiles; nunca escribir en ningún camino de error.
- [x] 1.4 Confirmar que la validación de flags/confianza/proyecto (`oc init`, `confianza`, `caduca_en`) sigue ocurriendo antes de la resolución/escritura (contrato actual preservado).

## 2. CLI (modo vigencia de `oc verify`)

- [x] 2.1 En `cli/main.py` (rama vigencia de `verify()`), pasar el argumento a la resolución path-aware de vigencia y renderizar las excepciones como `Error: <mensaje>` rojo + exit 2 (patrón actual), sin modificar la rama de modo externo ni el routing de `externo_flags` (D3).
- [x] 2.2 Verificar que el mensaje de éxito sigue nombrando el `id` del frontmatter (nunca la ruta) y que `--quiet`/otros flags vigentes no cambian; no tocar modo externo/progreso.
- [x] 2.3 Actualizar docstring/help de `verify` solo si hace falta para documentar la aceptación de rutas en modo vigencia; si cambia, regenerar `docs/commands.md` con `.venv/bin/python scripts/generate_docs.py`.

## 3. Tests (core + CLI) y regresión

- [x] 3.1 Core (`tests/core/test_query.py`): ruta absoluta y relativa a documento gestionado válido → actualiza vigencia, cuerpo byte-idéntico, solo ese archivo; ruta a draft/perfil existente con `entidad` → `FileNotFoundError` con mensaje E_NOTDOC+hint y archivo sin modificar; ruta a perfil sin `entidad` → hint cae al stem; ruta dentro de 10_docs con frontmatter inválido → E_BADFM; arg path-like inexistente / arg desconocido → E_NOEXIST byte-idéntico; confianza inválida / proyecto faltante conservan comportamiento. Afirmar que ningún archivo no objetivo se modifica.
- [x] 3.2 CLI (`tests/cli/test_verify.py`): reproducir los 2 bugs reportados (absoluta a `_meta/queue_drafts/jesus-huerta-de-soto.md`, relativa a `_meta/perfiles/friedrich-hayek.md`) → exit 2, rojo con E_NOTDOC+hint correcto, SIN "No existe el documento", archivo byte-idéntico. Añadir caso ruta absoluta/relativa a documento válido → exit 0, verde con id, body byte-idéntico. Añadir E_BADFM, no-encontrado, directorio, symlink a doc (éxito) y symlink roto (E_NOEXIST).
- [x] 3.3 Regresión: los 8 tests vigentes de vigencia (core+CLI) pasan SIN modificación; tests de modo externo/`--entity`/`--quiet`/progreso (`tests/cli/test_verify_cli.py`) pasan sin cambios; `tests/core/test_verification_core.py` intacto.
- [x] 3.4 Ejecutar `.venv/bin/python -m pytest tests/ -q` completo en verde. Ejecutar `openspec validate fix-verify-vigencia-paths --strict`.

## 4. Cierre spec

- [x] 4.1 Marcar `[x]` los criterios de aceptación AC1-AC9 abajo cuando queden verificados por tests/código.
- [x] 4.2 Confirmar que no se tocó `schemas/`, `mcp_server/`, `core/verification.py`, prompts ni `pyproject.toml`; confirmar que `_resolver_documento` mantiene su contrato (D1) y que la nota de candidato futuro queda en `design.md`.

## Acceptance Criteria

- [x] AC1 Un argumento path-like que resuelve a un archivo regular existente y es un documento gestionado reconocido (absoluto o relativo) aplica vigencia a exactamente ese archivo: exit 0, mensaje verde con el `id` del frontmatter (no la ruta), cuerpo byte-idéntico, ningún otro archivo modificado.
- [x] AC2 Un archivo existente que NO es documento de vigencia produce rojo `Error: '<arg>' existe pero no es un documento de vigencia.` (+ ` Para verificarlo usa: oc verify --entity "<identidad>"` cuando la identidad se deriva de `entidad` o, en su defecto, del stem), exit 2, archivo sin modificar — y NUNCA el mensaje `No existe el documento`.
- [x] AC3 Un archivo existente dentro de `00_inbox/10_docs/` cuyo frontmatter no es un `DocumentoMetadata` válido produce rojo `Error: '<arg>' existe pero su frontmatter no es un documento válido.`, exit 2, sin hint, sin modificar.
- [x] AC4 Un argumento inexistente (o path-like que no resuelve a archivo regular) sin match id/stem produce `Error: No existe el documento '<arg>'.` byte-idéntico al actual, exit 2.
- [x] AC5 La resolución por id/stem, el orden inbox→docs, la validación de flags, el error de proyecto faltante, el mensaje de éxito y los exit codes se mantienen; todos los tests de vigencia preexistentes pasan sin modificación.
- [x] AC6 No se escribe ninguna clave `vigencia:` en archivos fuera de `00_inbox/10_docs/`; `PerfilDraft`/schemas intactos; `oc verify --apply` sobre drafts sigue validando.
- [x] AC7 Core sin Rich/Typer: lanza `FileNotFoundError`/`ValueError` con el texto exacto; la CLI los renderiza en rojo. Sin nuevas dependencias runtime.
- [x] AC8 Modo externo, `--entity`, `--quiet`, progreso, `mcp_server/`, prompts y cache/rate-limit/matching intactos; suite completa en verde.
- [x] AC9 Solo `oc verify` gana resolución por ruta; `_resolver_documento` conserva su contrato para los otros comandos; la decisión D1 y el candidato futuro quedan registrados en `design.md`.
