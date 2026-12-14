# Tasks: add-profile-packaging

## 1. Artefactos (FASE 1)
- [x] 1.1 Crear proposal.md, design.md, tasks.md y los deltas ADDED de
      cli-layer (2 requisitos) y core-generation (1 requisito)
- [x] 1.2 Validar con `openspec validate 2026-12-14-add-profile-packaging --strict`
      y esperar la aprobación del usuario para la FASE 2

## 2. Fase 2 — implementación (tras aprobación)
- [x] 2.1 `core/generation/packaging.py`: `empaquetar_perfiles(rutas, output,
      strip_refs)` (tar.gz plano + manifest + `sin_referencias`) y
      `desempaquetar_perfiles(archivo, destino)` (validación all-or-nothing +
      merge variantes/obras con gana lo local, cuerpo byte a byte); dataclasses
      congeladas de resultado
- [x] 2.2 `cli/main.py`: `export profiles [nombres...]|--all
      [--strip-references] [--output]` (tras `export obsidian`) y grupo
      `import` con `profiles <archivo>`: mensajes exactos, exit codes, sin LLM
- [x] 2.3 Tests core (`tests/core/generation/test_packaging.py`): manifest con
      fecha y lista; strip deja solo el placeholder y el resto byte a byte;
      fuentes intactas; unpack escribe nuevos byte a byte; merge gana lo local;
      rechaza tar-slip/manifest ausente con `ValueError` sin escribir
- [x] 2.4 Tests CLI (`tests/cli/test_profile_packaging.py`): export con nombres
      y con `--all`; strip; nombre inexistente → exit 2 sin paquete; sin
      selección → exit 2; `--all` vacío → amarillo exit 0; sin init → exit 2;
      import nuevos/merge sin sobrescribir/paquete inválido exit 2/sin init
      exit 2/sin `config.yaml` exit 0

## 3. Verificación
- [x] 3.1 `pytest tests/core/generation/test_packaging.py tests/cli/test_profile_packaging.py -v` en verde
- [x] 3.2 `pytest tests/ -q` en verde
- [x] 3.3 `openspec validate 2026-12-14-add-profile-packaging --strict` en verde
- [x] 3.4 Regenerar `docs/commands.md` (los comandos nuevos sí aparecen en el doc)
