# Tasks: add-split-command

## 1. Artefactos (FASE 1)

- [x] 1.1 Crear proposal.md, design.md, tasks.md y deltas (cli-layer ADDED, core-generation ADDED, documento-schema ADDED)
- [x] 1.2 Validar con `openspec validate add-split-command --strict` y esperar aprobación del usuario

## 2. Fase 2 — esquema y core (tras aprobación)

- [x] 2.1 `schemas/documento.py`: campos opcionales `libro_original: str | None` y `numero_capitulo: int | None` (con `ge=1`)
- [x] 2.2 `core/generation/split.py`: `PuntoDivision` y `detectar_secciones` (heurística con patrones por defecto/`patron`, estrategia LLM con índice y fallback de 5000 chars numeradas)
- [x] 2.3 `core/generation/split.py`: `dividir_en_capitulos` (resolución, puntos, preámbulo, carpeta `<id>/` o `salida`, frontmatter heredado + overrides, `cap-NN.md`)
- [x] 2.4 Tests `tests/core/generation/test_split.py`: detección heurística, patrón propio, estrategia LLM (índice y fallback), sin secciones, metadatos de capítulo, carpeta de salida

## 3. Fase 2 — CLI (tras aprobación)

- [x] 3.1 `cli/main.py`: `oc split <documento>` con `--llm`, `--pattern`, `--dry-run`, `--output`
- [x] 3.2 Tests `tests/cli/test_split.py`: división heurística, dry-run sin archivos, sin secciones (amarillo exit 0), `--pattern`, `--llm`, `--output`, proyecto no inicializado

## 4. Fase 2 — integración con quotes (tras aprobación)

- [x] 4.1 `core/generation/quotes.py`: `extraer_citas_libro` detecta la carpeta de capítulos y procesa capítulo por capítulo; fallback al chunking completo
- [x] 4.2 Tests: quotes con carpeta de capítulos, quotes sin carpeta (regresión), carpeta vacía

## 5. Verificación

- [x] 5.1 `pytest tests/ -q` en verde (sin romper los existentes)
- [x] 5.2 `openspec validate add-split-command --strict` en verde
