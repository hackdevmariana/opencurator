# Tasks: add-search-stats

## 1. Artefactos (FASE 1)

- [x] 1.1 Crear proposal.md, design.md, tasks.md y deltas (cli-layer ADDED,
       core-query MODIFIED)
- [x] 1.2 Validar con `openspec validate add-search-stats --strict` y esperar
       aprobación del usuario

## 2. Fase 2 — core (tras aprobación)

- [x] 2.1 `core/query.py`: dataclasses `GlosarioEstadisticas` y `Estadisticas`
- [x] 2.2 `estadisticas(base)` con conteos, agrupación de autores con
       `normalizar_autor`, tops y orden determinista
- [x] 2.3 Tests `tests/core/test_query.py`: fixture de 3 documentos, 2 autores
       repetidos, glosario con 1 placeholder y 1 perfil

## 3. Fase 2 — CLI (tras aprobación)

- [x] 3.1 `oc search <consulta>` (`--campo`, `--limite`, tabla, resumen)
- [x] 3.2 `oc stats` (4 paneles, aviso amarillo sin glosario)
- [x] 3.3 Tests `tests/cli/test_search.py` y `tests/cli/test_stats.py`

## 4. Fase 2 — docs (tras aprobación)

- [x] 4.1 `docs/CLI_SPEC.md`: secciones `oc search` y `oc stats` con opciones,
       salida y exit codes

## 5. Verificación

- [x] 5.1 `pytest tests/ -q` en verde
- [x] 5.2 `openspec validate add-search-stats --strict` en verde
