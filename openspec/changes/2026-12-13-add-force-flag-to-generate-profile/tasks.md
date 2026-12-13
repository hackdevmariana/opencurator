# Tasks: add-force-flag-to-generate-profile

## 0. Precondición
- [x] 0.1 Archivar `add-profile-variants-flag` (`openspec archive … -y`) para
      actualizar la base del requisito antes de escribir el delta

## 1. Artefactos (FASE 1)
- [x] 1.1 Crear proposal.md, design.md, tasks.md y el delta cli-layer
      (MODIFIED)
- [x] 1.2 Validar con `openspec validate 2026-12-13-add-force-flag-to-generate-profile --strict`
      y esperar la aprobación del usuario para la Fase 2

## 2. Fase 2 — implementación (tras aprobación)
- [x] 2.1 `cli/main.py`: opción `--force`/`--standalone` en `generate profile`;
      rama standalone (valida init, sin LLM/config, esqueleto vía
      `renderizar_markdown`, mensaje exacto, variantes combinables)
- [x] 2.2 Tests CLI: crea sin documentos; `--force --auto-variantes`; sin
      init → exit 2; sin `config.yaml` → exit 0; sin menciones sin `--force`
      sigue en exit 2; `--force` gana con menciones; slug inválido → exit 2;
      preserva `variantes` existentes al sobrescribir

## 3. Verificación
- [x] 3.1 `pytest tests/ -q` en verde
- [x] 3.2 `openspec validate 2026-12-13-add-force-flag-to-generate-profile --strict` en verde
