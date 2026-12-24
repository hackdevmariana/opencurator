# Tasks: add-triage-page-filter

## 1. Artefactos (FASE 1)
- [x] 1.1 Crear proposal.md, design.md, tasks.md y los deltas ADDED de
      cli-layer y core-page-filter
- [x] 1.2 Validar con `openspec validate 2026-12-22-add-triage-page-filter --strict`
      y esperar la aprobación del usuario para la FASE 2

## 2. Fase 2 — implementación (tras aprobación)
- [x] 2.1 `core/page_filter.py`: modelo/función determinista de conteo y filtro
      por páginas (sin LLM, sin mover archivos), con decisiones
      aceptado/rechazado_demasiado_corto/rechazado_demasiado_largo/desconocido
- [x] 2.2 `cli/main.py`: flags `--min-pages`/`--max-pages`, validación,
      filtro antes del LLM, columna `Páginas`, resumen de conteos, avisos por
      archivo desconocido, rechazo a `triage/_rejected/`, log JSONL en apply,
      config condicional cuando hay flags
- [x] 2.3 Tests core (`tests/core/test_page_filter.py`): PDF conocido,
      0 páginas, PDF cifrado/corrupto desconocido, no-PDF desconocido,
      min/max inclusivos, min/max ausentes, min>max inválido en caller/validador
      según API, sin LLM
- [x] 2.4 Tests CLI (`tests/cli/test_triage_page_filter.py`): dry-run no mueve
      ni escribe log y sale 1; apply mueve rechazados a `triage/_rejected/` y
      escribe JSONL; aceptados siguen a clasificación; desconocidos pasan con
      aviso; colisión no sobrescribe; config faltante solo cuando hay archivos
      que pasan; sin flags comportamiento actual; flags inválidos exit 2
- [x] 2.5 Regenerar `docs/commands.md` si cambian las opciones del comando

## 3. Verificación
- [x] 3.1 `pytest tests/core/test_page_filter.py tests/cli/test_triage_page_filter.py -v` en verde
- [x] 3.2 `pytest tests/ -q` en verde
- [x] 3.3 `openspec validate 2026-12-22-add-triage-page-filter --strict` en verde
