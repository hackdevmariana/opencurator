# Tasks: add-remove-command

## 1. Artefactos (FASE 1)
- [x] 1.1 Crear proposal.md, design.md, tasks.md y los deltas
      (core-query MODIFIED, cli-layer ADDED)
- [x] 1.2 Validar con `openspec validate 2026-12-09-add-remove-command --strict`
      y esperar aprobación del usuario

## 2. Fase 2 — core (tras aprobación)
- [x] 2.1 Dataclasses `ReferenciaEntrante` y `ResumenBorrado` +
      `referencias_entrantes` y `eliminar_documento` en `core/query.py`
      (orden: resolver → referencias → ValueError sin cascade → purga → unlink)
- [x] 2.2 Referencias de spec en el docstring de `core/query.py`; sin
      dependencias Rich/Typer ni LLM/config en el core

## 3. Fase 2 — CLI
- [x] 3.1 `@app.command("remove")` en `cli/main.py` con `--cascade` y
      `--yes`, flujo resolver → pre-chequeo → `typer.confirm` → eliminar,
      mensajes verde/amarillo/rojo; referencia de spec en el docstring

## 4. Fase 2 — tests
- [x] 4.1 `tests/core/test_query.py`: referencias detectadas (relación y
      basado_en, con orden), borrado sin referencias, cascade purga y
      preserva cuerpos, sin cascade con referencias → ValueError sin borrar,
      capítulos intactos, desconocido → FileNotFoundError
- [x] 4.2 `tests/cli/test_remove.py`: confirmación con input, `--yes` salta
      el prompt, cancelación amarilla exit 0, referencias sin cascade exit 2
      (sin prompt), cascade con conteos, inexistente exit 2, sin proyecto
      exit 2

## 5. Verificación
- [x] 5.1 `pytest tests/ -q` en verde (sin romper los existentes)
- [x] 5.2 `openspec validate 2026-12-09-add-remove-command --strict` en verde
