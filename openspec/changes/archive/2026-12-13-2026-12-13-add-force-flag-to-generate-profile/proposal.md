# add-force-flag-to-generate-profile

## Why
Deadlock: para renombrar un PDF con `oc rename-pdfs` hace falta el perfil de
la entidad, pero el perfil solo se genera tras ingerir el documento. `--force`
permite crear el esqueleto del perfil antes de ingerir nada.

## What Changes
- cli-layer (MODIFIED): `generate profile` acepta `--force` (alias
  `--standalone`): escribe `_meta/perfiles/<slug>.md` sin buscar menciones ni
  llamar al LLM. Compatible con `--variantes` / `--auto-variantes`. Resumen
  con mensaje standalone. Slug inválido y proyecto sin init siguen en exit 2.

## Capabilities

### New Capabilities
- None.

### Modified Capabilities
- `cli-layer`: requisito "the CLI MUST expose a generate command group".

## Impact
- `cli/main.py`: flag `--force` y rama standalone en `generate profile`
- `tests/cli/test_generate_profile.py`: tests nuevos
- Sin cambios en `core/`, `schemas/` ni `docs/commands.md` (reutiliza
  `renderizar_markdown` tal cual)
- Precondición cumplida: `add-profile-variants-flag` archivado antes de
  escribir este change
