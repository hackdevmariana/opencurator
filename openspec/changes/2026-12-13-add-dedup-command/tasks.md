# Tasks: add-dedup-command

## 1. Artefactos (FASE 1)
- [x] 1.1 Crear proposal.md, design.md, tasks.md y los deltas cli-layer y
      core-ingestion (ADDED)
- [x] 1.2 Validar con `openspec validate 2026-12-13-add-dedup-command --strict`
      y esperar la aprobación del usuario para la Fase 2

## 2. Fase 2 — implementación (tras aprobación)
- [x] 2.1 Crear `core/ingestion/dedup.py` con `detectar_duplicados`
      (hash SHA-256, `convertir_pdf`, `SequenceMatcher(autojunk=False)`,
      componentes conexas) y `elegir_conservado` puro
- [x] 2.2 Añadir el comando `dedup` en `cli/main.py` (tabla Rich, avisos
      amarillos, validaciones, `--delete`, exit 1/0/2)
- [x] 2.3 Tests core en `tests/core/ingestion/test_dedup.py` (umbral,
      agrupación, hash idéntico con el PDF fixture, regla de conservación)
- [x] 2.4 Tests CLI en `tests/cli/test_dedup.py` (tabla y exit 1, `--delete`
      conserva el nombre limpio, sin PDFs exit 0, directorio inexistente exit 2,
      threshold inválido exit 2, PDF ilegible saltado, sin proyecto OK)
- [x] 2.5 Regenerar `docs/commands.md` con `python scripts/generate_docs.py`

## 3. Verificación
- [x] 3.1 `pytest tests/ -q` en verde
- [x] 3.2 `openspec validate 2026-12-13-add-dedup-command --strict` en verde
