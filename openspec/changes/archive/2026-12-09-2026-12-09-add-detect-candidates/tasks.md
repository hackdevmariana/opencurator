# Tasks: add-detect-candidates

## 1. Artefactos (FASE 1)
- [x] 1.1 Crear proposal.md, design.md, tasks.md y deltas (core-query ADDED,
      cli-layer ADDED)
- [x] 1.2 Validar con `openspec validate 2026-12-09-add-detect-candidates --strict`
      y esperar aprobación del usuario

## 2. Fase 2 — core (tras aprobación)
- [x] 2.1 `core/query.py`: dataclass `ParCandidato` (origen, destino, señales)
      + `detectar_candidatos(base)` puro (pares i<j, 4 señales, solo no
      vacías, orden (origen, destino))
- [x] 2.2 Señales: autores con `normalizar_autor` (orden y grafía del origen),
      conceptos/tags exactos, `cita_directa` por slug de título en `fuentes`
- [x] 2.3 Tests `tests/core/test_query.py`: fixture de 3 documentos (autor
      compartido, conceptos compartidos, par sin señales), tags, cita en ambos
      sentidos, proyecto vacío, sin proyecto, sin escritura

## 3. Fase 2 — CLI
- [x] 3.1 `cli/main.py`: comando `detect-candidates` (default
      `_meta/candidates.json`, `--output`, mensajes verde/amarillo, mkdir del
      padre, sin config/LLM)
- [x] 3.2 Tests `tests/cli/test_detect_candidates.py`: archivo por defecto,
      `--output` personalizado, sin candidatos (sin archivo), sin proyecto,
      sin config.yaml

## 4. Verificación
- [x] 4.1 `pytest tests/ -q` en verde (sin romper los existentes)
- [x] 4.2 `openspec validate 2026-12-09-add-detect-candidates --strict` en verde
