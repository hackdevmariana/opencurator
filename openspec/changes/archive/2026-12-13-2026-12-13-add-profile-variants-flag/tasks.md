# Tasks: add-profile-variants-flag

## 1. Artefactos (FASE 1)
- [x] 1.1 Crear proposal.md, design.md, tasks.md y los deltas
      (cli-layer MODIFIED, core-generation ADDED)
- [x] 1.2 Validar con `openspec validate 2026-12-13-add-profile-variants-flag --strict`
      y esperar la aprobación del usuario para la Fase 2

## 2. Fase 2 — implementación (tras aprobación)
- [x] 2.1 `core/generation/profile.py`: `generar_variantes_automaticas`
      (8 reglas, dedup exacto, orden case-insensitive) y
      `mergear_variantes` (dedup case-insensitive, primera gana)
- [x] 2.2 `core/generation/profile.py`: `renderizar_markdown` acepta
      `variantes_nuevas` opcional y fusiona con las previas
- [x] 2.3 `cli/main.py`: flags `--variantes` / `--auto-variantes` en
      `generate profile` (parseo por comas, combo de ambos, vacío → None)
- [x] 2.4 Tests de core: reglas automáticas, bordes (1 y 2 tokens,
      partículas, duplicados exactos), merge (orden, strip, case-insensitive)
- [x] 2.5 Tests de render: fusiona nuevas con existentes; `None` solo
      preserva
- [x] 2.6 Tests de CLI (`tests/cli/test_generate_profile.py`): variantes
      manuales, automáticas, flags combinados y sin flags

## 3. Verificación
- [x] 3.1 `pytest tests/ -q` en verde
- [x] 3.2 `openspec validate 2026-12-13-add-profile-variants-flag --strict` en verde
- [x] 3.3 Comprobar que `docs/commands.md` no requiere regeneración (solo
      docstrings de primer nivel; regenerar si hiciera falta)
