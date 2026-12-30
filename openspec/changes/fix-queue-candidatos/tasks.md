## 1. Spec (FASE 1 - no implementar hasta aprobación)

- [x] 1.1 Revisar el requirement base `process MUST resolve ambiguity explicitly and persist clarification state` en `openspec/specs/core-queue/spec.md` y confirmar el header exacto para el delta MODIFIED.
- [x] 1.2 Redactar el delta MODIFIED (regla N>1/N<=1, trazabilidad en cola para `necesita_clarificación`, escenarios interactivo/parked/alta-multi/single-empty).
- [x] 1.3 Validar: `openspec validate fix-queue-candidatos --strict`.

## 2. Implementación (FASE 2 - tras aprobación)

- [x] 2.1 **Diagnóstico (primero):** (a) inspeccionar el artefacto real
  `_meta/queue_drafts/murray-rothbard.md` y su git blame; (b) buscar en la rama
  interactiva de `core/queue.py` un filtro que excluya el candidato elegido
  (hipótesis principal: `[c for c in candidatos if c != elegido]`); (c) añadir
  test de reproducción con N=2 y selector elige opción 2 que afirme borrador
  existe, `entidad` = elegida, `candidatos_propuestos` contiene los 2. Si pasa
  en HEAD tras (a)-(b) → documentar origen del artefacto; si falla → corregir
  la capa que pierde el candidato.
- [x] 2.2 Aplicar la regla N<=1 → `[]` en la construcción del borrador (`core/queue.py`), basada en la lista canónica post-normalización/dedupe. No tocar prompts ni la llamada LLM.
- [x] 2.3 Test core: resolución con 1 candidato → `candidatos_propuestos == []`.
- [x] 2.4 Test core: resolución con 0 candidatos + entidad resuelta → `candidatos_propuestos == []`.
- [x] 2.5 Test core: confianza alta con N=2 (sin prompt) → frontmatter registra los 2.
- [x] 2.6 Extender test core `ambiguedad_sin_input_marca_clarificacion`: afirmar que la línea de cola conserva los 2 candidatos y que no se escribe borrador.
- [x] 2.7 Extender test CLI TTY `test_process_apply_ambiguedad_tty_pide_seleccion`: afirmar que el frontmatter del borrador contiene los 2 candidatos y la entidad elegida.
- [x] 2.8 Extender test CLI `test_process_apply_ambiguedad_no_input_marca_clarificacion`: afirmar que no hay borrador y la línea de cola conserva los 2 candidatos.
- [x] 2.9 Ejecutar `.venv/bin/python -m pytest tests/ -q` en verde.
- [x] 2.10 Revalidar `openspec validate fix-queue-candidatos --strict`.

## 3. Verificación

- [x] 3.1 `openspec validate fix-queue-candidatos --strict` pasa.
- [x] 3.2 `.venv/bin/python -m pytest tests/ -q` sin regresiones.
- [x] 3.3 Ningún cambio en prompts, `_llamar_llm`, `cli/main.py`, `schemas/perfil.py` ni `mcp_server/`.

## Acceptance Criteria

- [x] AC1 (interactivo, N>1): con LLM devolviendo 2 candidatos y selección del usuario, el borrador tiene `candidatos_propuestos` con los 2 (incluido el elegido) y `entidad` = elegida.
- [x] AC2 (no ambiguo, N<=1): resolución con 0 o 1 candidato produce `candidatos_propuestos: []`.
- [x] AC3 (parked, sin frontmatter): en `--no-input`/no-TTY o skip interactivo, no se escribe borrador y la línea de cola `candidatos:` conserva los N candidatos; estado `necesita_clarificación`.
- [x] AC4 (confianza alta, N>1): sin prompt, el borrador registra los N candidatos.
- [x] AC5 (calidad): `pytest tests/ -q` verde, `openspec validate fix-queue-candidatos --strict` válido, sin cambios en prompts/LLM/CLI/schema.
