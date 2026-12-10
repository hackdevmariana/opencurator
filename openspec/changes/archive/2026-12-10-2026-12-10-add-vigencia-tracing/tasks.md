# Tasks: add-vigencia-tracing

## 1. Artefactos (FASE 1)
- [x] 1.1 Crear proposal.md, design.md, tasks.md y los deltas
      (revision-schema MODIFIED+ADDED, core-query ADDED×2+MODIFIED,
      cli-layer ADDED×2+MODIFIED)
- [x] 1.2 Validar con `openspec validate 2026-12-10-add-vigencia-tracing --strict`

## 2. Fase 2 — schema
- [x] 2.1 `schemas/revision.py`: campos de trazabilidad en VigenciaMetadata +
      `model_validator` acotado a bloques con trazabilidad
- [x] 2.2 `cli/config.py`: campo opcional `curador` en AppConfig
- [x] 2.3 Tests en `tests/schemas/test_revision_schema.py`: campos aceptados,
      nivel_confianza inválido, validación cruzada (vigente con trazabilidad
      sin fecha → error; obsoleto conserva contexto; legado sin trazabilidad →
      válido)

## 3. Fase 2 — core
- [x] 3.1 `core/query.py`: `DocumentoVencido` (+ `verificado_por`),
      `documentos_vencidos`, `vigencia_caducada`
- [x] 3.2 `core/query.py`: `actualizar_vigencia` (patrón `añadir_nota`, cuerpo
      byte a byte, valida `confianza` antes de escribir)
- [x] 3.3 `core/query.py`: `Estadisticas.vencidos` y `vencidos_por_confianza`
      + cálculo en `estadisticas`
- [x] 3.4 Tests en `tests/core/test_query.py`: fixture de 3 documentos (uno
      recién verificado, uno de 200 días, uno sin `fecha_verificacion`),
      filtro y orden, umbral estricto, caducados, `actualizar_vigencia`
      (escritura, conservación de campos no dados, errores sin escritura,
      cuerpo intacto), `estadisticas.vencidos`

## 4. Fase 2 — CLI
- [x] 4.1 `@app.command("check-vigencia")` con `--dias` y `--caducados`
      (tabla, mensajes, exit codes; sin config ni LLM)
- [x] 4.2 `@app.command("verify")` con `--fuente`, `--confianza`,
      `--caduca-en`, `--verificador` delegando en `actualizar_vigencia`
- [x] 4.3 `_panel_documentos`: línea `Vencidos: N` siempre + tabla
      `Por nivel de confianza` cuando N > 0
- [x] 4.4 Tests: `tests/cli/test_check_vigencia.py` y
      `tests/cli/test_verify.py` (nuevos) + línea/tabla en
      `tests/cli/test_stats.py`

## 5. Documentación
- [x] 5.1 `docs/DATA_MODEL.md`: bloque VigenciaMetadata actualizado

## 6. Verificación
- [x] 6.1 `pytest tests/ -q` en verde (sin romper los existentes)
- [x] 6.2 `openspec validate 2026-12-10-add-vigencia-tracing --strict` en verde
