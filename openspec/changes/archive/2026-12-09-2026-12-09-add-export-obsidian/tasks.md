# Tasks: add-export-obsidian

## 1. Artefactos (FASE 1)
- [x] 1.1 Crear proposal.md, design.md, tasks.md y los deltas
      (core-export ADDED, cli-layer ADDED)
- [x] 1.2 Validar con `openspec validate 2026-12-09-add-export-obsidian --strict`
      y esperar aprobación del usuario

## 2. Fase 2 — core (tras aprobación)
- [x] 2.1 Paquete `core/export/` con `__init__.py` y `obsidian.py`:
      `renderizar_documento_obsidian` (pure) y `exportar_obsidian` (I/O única)
- [x] 2.2 Sin dependencias Rich/Typer ni LLM/config en el core

## 3. Fase 2 — CLI
- [x] 3.1 Sub-app `export` + `@export_app.command("obsidian")` en
      `cli/main.py` con `--output` (default `_export/obsidian`) y `--clean`,
      mensajes verde/amarillo y salida vacía sin crear carpeta

## 4. Fase 2 — tests
- [x] 4.1 `tests/core/export/test_obsidian.py` (+ `__init__.py`): aliases,
      sección Relaciones con enlace/nota, relación rota sin alias, sin
      relaciones (cuerpo byte a byte), `exportar_obsidian` escribe `<id>.md`,
      `clean` borra huérfanos, contadores, omitidos, vacío sin mkdir,
      FileNotFoundError sin proyecto
- [x] 4.2 `tests/cli/test_export_obsidian.py`: ruta default, `--output`
      personalizado con padres, `--clean`, sin proyecto exit 2, proyecto vacío
      amarillo exit 0, mensaje con omitidos, originales intactos

## 5. Verificación
- [x] 5.1 `pytest tests/ -q` en verde (sin romper los existentes)
- [x] 5.2 `openspec validate 2026-12-09-add-export-obsidian --strict` en verde
