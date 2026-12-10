# Tasks: add-criterion-document-type

## 1. Artefactos (FASE 1)

- [x] 1.1 Crear proposal.md, design.md, tasks.md y los cinco deltas
      (documento-schema MODIFIED+ADDED, core-generation ADDED, core-query
      MODIFIED, cli-layer ADDED+MODIFIED, mcp-layer MODIFIED)
- [x] 1.2 Validar con `openspec validate 2026-12-10-add-criterion-document-type --strict`
      y esperar aprobación del usuario para la Fase 2
- [x] 1.3 Delta core-query generado desde la spec base vigente
      (`add-remove-command` ya archivado, sin otros changes activos)

## 2. Fase 2 — schema

- [x] 2.1 `schemas/enums.py`: valor `criterio` en `TipoDocumento`;
      `schemas/documento.py`: `NIVELES_CRITERIO`, campos
      `nivel`/`ambito`/`fecha_decision`, validador de `ambito` no vacío y
      `model_validator` cruzado criterio/no-criterio
- [x] 2.2 Tests en `tests/schemas/test_documento_schema.py`: criterio válido con
      nivel, criterio sin nivel, campos de criterio en un tipo fuente, nivel
      inválido, ambito vacío y documentos existentes sin los campos nuevos

## 3. Fase 2 — core

- [x] 3.1 `core/generation/criterion.py`: `ResumenCriterio`,
      `renderizar_criterio`, `crear_criterio` y `listar_criterios`
- [x] 3.2 `core/query.py`: `criterios_totales` y `criterios_por_nivel` en
      `Estadisticas` + conteo en el bucle `leer_metadatos` existente
- [x] 3.3 Tests: `tests/core/generation/test_criterion.py` (frontmatter válido,
      sección por nivel, descripción en el cuerpo, no sobrescribe, filtro por
      nivel) y conteo por nivel en `tests/core/test_query.py`

## 4. Fase 2 — CLI

- [x] 4.1 `oc generate criterion` en `generate_app` + línea `Criterios: N` y
      tabla `Por nivel de criterio` en `_panel_documentos`
- [x] 4.2 Tests: `tests/cli/test_generate_criterion.py` (crea, duplicado exit 2,
      nivel inválido exit 2, sin proyecto exit 2, descripción en el cuerpo) y
      panel en `tests/cli/test_stats.py` (incluye orden ascendente de la tabla)

## 5. Fase 2 — MCP

- [x] 5.1 `list_criteria` en `mcp_server/server.py` + aserciones de 6 a 7
      herramientas actualizadas en los tests existentes
- [x] 5.2 Tests de `list_criteria` con y sin filtro de nivel

## 6. Verificación

- [x] 6.1 `pytest tests/ -q` en verde (687 passed)
- [x] 6.2 `openspec validate 2026-12-10-add-criterion-document-type --strict` en verde
