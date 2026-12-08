# Tasks: add-split-from-index

## 1. Artefactos (FASE 1)
- [x] 1.1 Crear proposal.md, design.md, tasks.md y deltas (cli-layer MODIFIED, core-generation MODIFIED)
- [x] 1.2 Validar con `openspec validate 2026-12-08-add-split-from-index --strict` y esperar aprobación del usuario

## 2. Fase 2 — core (tras aprobación)
- [x] 2.1 `core/generation/split.py`: `detectar_secciones_desde_indices(cuerpo, titulos)` con normalización (casefold, sin diacríticos, espacios colapsados + mapa de offsets), regla de cierre de línea con fallback libre, dedupe de títulos repetidos y orden por posición
- [x] 2.2 `core/generation/split.py`: `dividir_en_capitulos(..., titulos_indice=None)` detecta por índice cuando se pasa (estrategia/llm/patron no se usan); preámbulo y frontmatter sin cambios
- [x] 2.3 Tests `tests/core/generation/test_split.py`: cuerpo plano + títulos → cortes exactos; título ausente → sin punto; todos ausentes → lista vacía; preámbulo → capítulo 1 con el título original; título repetido → un solo punto; título en mayúsculas/tildes/saltos de línea → match

## 3. Fase 2 — CLI (tras aprobación)
- [x] 3.1 `cli/main.py`: opción `--from-index <ruta>`, lectura UTF-8 con comentarios `#`, avisos `Aviso: no se encontró '<titulo>' en el cuerpo`, aborto `No se encontró ningún título del índice en '<documento>'` (amarillo exit 0), índice sin títulos (amarillo exit 0) y exclusividad con `--llm`/`--pattern` (ValueError → exit 2)
- [x] 3.2 Tests `tests/cli/test_split.py`: `--from-index` divide (escritura y `--dry-run`), `--from-index` + `--llm` → exit 2, `--from-index` + `--pattern` → exit 2, índice vacío/solo comentarios → amarillo exit 0, título no encontrado → aviso y el resto se divide, ninguno encontrado → amarillo exit 0 sin carpeta

## 4. Verificación
- [x] 4.1 `pytest tests/ -q` en verde (sin romper los existentes)
- [x] 4.2 `openspec validate 2026-12-08-add-split-from-index --strict` en verde
