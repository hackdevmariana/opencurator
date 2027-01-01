## 1. Spec (FASE 1 - no implementar hasta aprobación)

- [x] 1.1 Revisar brief + código real: `core/verification.py` (`verificar_terceros`, fases Pass1/Pass2/apply, `_listar_targets`, metas/targets order) y `cli/main.py` (verify externo, avisos/tabla/final status, stream stdout vía Rich).
- [x] 1.2 Confirmar estructura OpenSpec y capacidades: `core-verification` es capability nueva aún no en base (creada por `add-verification-module`, no archivada) → deltas ADDED (precedent); `cli-layer` existe en base.
- [x] 1.3 Delta ADDED `core-verification`: eventos de progreso deterministas por archivo/fase (hook opcional, datos planos, sin Rich), definición de Y, orden, sub-eventos de obras, sin eventos cuando Y=0, default = comportamiento actual.
- [x] 1.4 Delta ADDED `cli-layer`: render de progreso en stderr (formato/TTY/non-TTY/truncamiento), alcance (solo externo, dry-run y --apply), no interferencia, y `--quiet` con matriz de silencio.
- [x] 1.5 proposal.md + design.md (D1-D8, edge cases, supuestos A1-A4, test plan P1-P28).
- [x] 1.6 `openspec validate add-verify-progress --strict`.

## 2. Implementación core (FASE 2 - tras aprobación)

- [x] 2.1 Añadir hook opcional de progreso a `verificar_terceros` (dataclass/estructura plana de evento; sin Rich/Typer). Default `None` sin cambio de comportamiento.
- [x] 2.2 Emitir eventos de resolución (Pass 1 autor/concepto, luego Pass 2 obra) con X monotónico sobre Y; un evento por archivo procesable.
- [x] 2.3 Emitir eventos de apply (inicio por archivo, luego k=0..N para obras cuando aplique) en orden de targets; sin eventos por llamada API.
- [x] 2.4 Tests core P1-P12 en `tests/core/test_verification_core.py` (secuencias, orden, dry-run==apply, Y=0, exclusiones, filtro, stem fallback, determinismo, hook None, sub-contador N+1).

## 3. Implementación CLI (FASE 3)

- [x] 3.1 Añadir `--quiet` a `oc verify` (externo); suprimir progreso y líneas `Aviso:` bajo `--quiet`; mantener errores/no-resultados/tabla/estado final.
- [x] 3.2 Renderizar progreso en stderr (TTY: reemplazo `\r` + newline final; non-TTY: líneas planas). Truncamiento Rich-aware al ancho de consola: entidad cede espacio, prefijo X/Y y sufijo obras intactos, `…` en límite de palabra.
- [x] 3.3 Pasar hook desde CLI (salvo `--quiet`); finalizar línea antes de avisos/tabla/error.
- [x] 3.4 Tests CLI P13-P28 en `tests/cli/test_verify_cli.py` (formato, streams, TTY/non-TTY, truncamiento, sub-contador, --quiet, vigencia, regresión).
- [x] 3.5 Regenerar `docs/commands.md` (`.venv/bin/python scripts/generate_docs.py`).
- [x] 3.6 `pytest tests/ -q` verde.

## 4. Verificación

- [x] 4.1 `openspec validate add-verify-progress --strict`.
- [x] 4.2 `pytest tests/ -q` sin regresiones (incluidos los 22 tests verify existentes sin modificar).
- [x] 4.3 Sin cambios en `pyproject.toml`, `schemas/`, prompts, `mcp_server/`, ni en el modo vigencia de `oc verify`; `core/verification.py` sin imports de Rich/Typer.

## Acceptance Criteria

- [x] AC1 (formato): cada línea coincide con `<etapa> X/Y: <entidad>...` (`etapa` ∈ {Resolviendo, Aplicando}); con obras: `Aplicando X/Y: <entidad> (obras k/N)...`.
- [x] AC2 (contadores): N archivos procesables → N eventos `Resolviendo` (1..N, monotónicos Pass1+Pass2) y N archivos aplicados (1..N) en orden targets; entidad = la de la tabla.
- [x] AC3 (modos): secuencia idéntica en dry-run y `--apply`; solo modo externo (vigencia intacta).
- [x] AC4 (silencio Y=0): sin progreso cuando no hay archivos procesables; mensaje "No se encontraron..." y exit 0 intactos.
- [x] AC5 (streams/no-interferencia): progreso en stderr; stdout sin líneas de progreso y con avisos/tabla/resumen finales intactos; exit codes 0/2 sin cambio.
- [x] AC6 (truncamiento): entidad truncada al ancho de consola con `…` (word-boundary cuando aplique); prefijo X/Y y sufijo `(obras k/N)` nunca truncados.
- [x] AC7 (TTY/non-TTY): TTY reemplaza en línea y finaliza con newline antes de salida posterior; non-TTY = líneas planas sin `\r` ni ANSI.
- [x] AC8 (sub-contador): solo en `Aplicando`, solo con obras; k avanza 0..N al cambiar de obra (no por llamada API); N+1 updates por archivo con obras.
- [x] AC9 (--quiet): suprime progreso y `Aviso:`; conserva errores, no-resultados, tabla y línea final de estado; sin efecto en vigencia.
- [x] AC10 (core puro): `core/verification.py` sin Rich/Typer; hook opcional con default `None` y comportamiento idéntico.
- [x] AC11 (regresión): tests P1-P28 nuevos pasan; suite completa `pytest tests/ -q` verde; tests verify existentes sin modificar.
- [x] AC12 (alcance): sin cambios en `pyproject.toml`, `schemas/`, prompts, `mcp_server/`, ni lógica de cache/rate-limit/matching.
