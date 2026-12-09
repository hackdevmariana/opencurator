# Tasks: add-link-command

## 1. Artefactos (FASE 1)
- [x] 1.1 Crear proposal.md, design.md, tasks.md y deltas (relacion-schema MODIFIED, documento-schema MODIFIED, core-query MODIFIED, cli-layer ADDED+MODIFIED)
- [x] 1.2 Validar con `openspec validate 2026-12-08-add-link-command --strict` y esperar aprobación del usuario

## 2. Fase 2 — schema (tras aprobación)
- [x] 2.1 `schemas/relacion.py`: modelo `Relacion` (Literal de tipo/estado/origen, nota y justificacion opcionales, extra="forbid", destino no vacío) + constante `TIPOS_RELACION`; eliminar `RelacionMetadata`
- [x] 2.2 `schemas/documento.py`: import y campo `relaciones: List[Relacion]`
- [x] 2.3 Reescribir `tests/schemas/test_relacion_schema.py` (los 12 adaptados: destino/tipo/nota/set canónico + trazabilidad con valores nuevos) y los 2 de `test_documento_schema.py`

## 3. Fase 2 — core
- [x] 3.1 `core/query.py`: `añadir_relacion(...) -> bool` con las 5 validaciones previas al escritor y el patrón de reescritura de `añadir_nota`; `leer_relaciones`
- [x] 3.2 `core/query.py`: `Estadisticas` gana `relaciones_totales` y `relaciones_por_tipo`; `estadisticas()` los calcula (desc por conteo, asc por tipo)
- [x] 3.3 Tests `tests/core/test_query.py`: destino válido + cuerpo intacto; destino inexistente → FileNotFoundError; auto-relación → ValueError; tipo inválido → ValueError con lista; duplicado → False sin escribir; leer_relaciones orden y `[]`; estadisticas con conteos correctos

## 4. Fase 2 — CLI
- [x] 4.1 `cli/main.py`: comando `link` (delegando en core, mensajes verde/amarillo) + integración en `stats` (línea `Relaciones totales` + tabla `Por tipo de relación`)
- [x] 4.2 Tests `tests/cli/test_link.py`: éxito, destino inexistente, tipo inválido (lista los 7), auto-relación, duplicado amarillo exit 0, sin proyecto exit 2 (oc init), `--nota` persistida; `tests/cli/test_stats.py`: línea y desglose por tipo

## 5. Verificación
- [x] 5.1 `pytest tests/ -q` en verde (sin romper los existentes)
- [x] 5.2 `openspec validate 2026-12-08-add-link-command --strict` en verde
