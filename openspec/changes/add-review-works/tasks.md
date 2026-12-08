# Tasks: add-review-works

## 1. Artefactos (FASE 1)

- [x] 1.1 Crear proposal.md, design.md, tasks.md y deltas (cli-layer ADDED, core-query MODIFIED)
- [x] 1.2 Validar con `openspec validate add-review-works --strict` y esperar aprobación del usuario

## 2. Fase 2 — core (tras aprobación)

- [x] 2.1 `core/query.py`: dataclass congelada `ObraResumen` (id, titulo, autor_original, ruta)
- [x] 2.2 `core/query.py`: `listar_obras_por_autor(base)` (agrupación por `normalizar_autor`, clave `desconocido`, orden por autor y título)
- [x] 2.3 Tests `tests/core/test_query.py`: fixture de documentos (2 de Mises, 1 de Hoppe, 1 sin autor) + orden, inválidos omitidos, proyecto ausente

## 3. Fase 2 — CLI (tras aprobación)

- [x] 3.1 `cli/main.py`: comando `review-works` con `--author`, `--unknown-only`, `--dry-run`, `--export-csv`
- [x] 3.2 `cli/main.py`: vista sin argumentos (autores y obras con ✓/?) y exportación CSV
- [x] 3.3 `cli/main.py`: modo interactivo por autor (menú 1-4, opción 2 condicional, asignación con `model_copy` + `to_frontmatter` + cuerpo)
- [x] 3.4 Tests `tests/cli/test_review_works.py`: sin argumentos, `--unknown-only`, `--export-csv`, asignación de autor interactivo con CliRunner

## 4. Verificación

- [x] 4.1 `pytest tests/ -q` en verde
- [x] 4.2 `openspec validate add-review-works --strict` en verde
