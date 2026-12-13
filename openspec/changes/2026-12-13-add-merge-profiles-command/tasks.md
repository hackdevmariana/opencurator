# Tasks: add-merge-profiles-command

## 1. Artefactos (FASE 1)
- [x] 1.1 Crear proposal.md, design.md, tasks.md y los deltas cli-layer y
      core-generation (ADDED)
- [x] 1.2 Validar con `openspec validate 2026-12-13-add-merge-profiles-command --strict`
      y esperar la aprobación del usuario para la Fase 2

## 2. Fase 2 — implementación (tras aprobación)
- [ ] 2.1 Crear `core/generation/profile_merger.py` con `detectar_duplicados`
      (frontmatter `entidad`/`variantes` + `normalizar_autor`, componentes
      conexas, primario por slug/contenido) y `fusionar_perfiles`
      (variantes con `mergear_variantes`, obras por `slugificar`, cuerpo y
      referencias combinadas), sin escribir
- [ ] 2.2 Añadir el comando `merge-profiles` en `cli/main.py` (tabla Rich,
      `--apply`, avisos amarillos, validaciones, exit 1/0/2)
- [ ] 2.3 Tests core en `tests/core/generation/test_profile_merger.py`
      (detección por variantes, grupo encadenado, primario, unión de
      variantes/obras, referencias, sin escritura)
- [ ] 2.4 Tests CLI en `tests/cli/test_merge_profiles.py` (dry-run no borra y
      exit 1, `--apply` borra el secundario, sin duplicados exit 0, `_meta`
      ausente exit 2, perfil corrupto omitido)
- [ ] 2.5 Regenerar `docs/commands.md` con `python scripts/generate_docs.py`

## 3. Verificación
- [ ] 3.1 `pytest tests/ -q` en verde
- [ ] 3.2 `openspec validate 2026-12-13-add-merge-profiles-command --strict` en verde
