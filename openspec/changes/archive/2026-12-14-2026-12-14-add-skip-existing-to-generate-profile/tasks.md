# Tasks: add-skip-existing-to-generate-profile

## 1. Artefactos (FASE 1)
- [x] 1.1 Crear proposal.md, design.md, tasks.md y el delta MODIFIED de cli-layer
- [x] 1.2 Validar con `openspec validate 2026-12-14-add-skip-existing-to-generate-profile --strict`
      y esperar la aprobación del usuario para la FASE 2

## 2. Fase 2 — implementación (tras aprobación)
- [x] 2.1 `cli/main.py`: opción `--skip-existing`/`--if-missing` en `generate profile`;
      unificar con la rama standalone de `--force` (slug → init → exists → skip/crear),
      aviso amarillo exacto, exit 0 sin resumen al omitir
- [x] 2.2 Tests CLI en `tests/cli/test_generate_profile.py` (7): crea si falta
      (esqueleto + resumen standalone, exit 0); omite existente sin tocarlo
      (bytes y mtime intactos); existente + `--auto-variantes` no lo toca;
      gana sobre `--force`; sin init → exit 2; slug inválido → exit 2 sin
      escribir; sin `config.yaml` → exit 0

## 3. Verificación
- [x] 3.1 `pytest tests/ -q` en verde
- [x] 3.2 `openspec validate 2026-12-14-add-skip-existing-to-generate-profile --strict` en verde
- [x] 3.3 `scripts/generate_docs.py` sin diff (los flags no se documentan)
