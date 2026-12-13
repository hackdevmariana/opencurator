# add-merge-profiles-command

## Why
Ejecutar `oc generate profile --force "Mises"` y luego
`oc generate profile --force "Ludwig von Mises"` crea dos perfiles
(`mises.md` y `ludwig-von-mises.md`) para la misma entidad, y no existe hoy
ninguna forma de revisarlos y unificarlos: `oc deduplicate` solo trata
documentos del inbox/docs por `hash_cuerpo`, no perfiles de `_meta/perfiles/`.

## What Changes
- cli-layer (ADDED): `oc merge-profiles [--apply]` — dry-run por defecto con
  tabla Rich `Perfil A · Perfil B · Acción`; solo `--apply` fusiona y borra los
  perfiles secundarios. Exit 1 si hay fusiones propuestas sin aplicar, 0 si no
  hay duplicados o se aplicaron, 2 en errores de ejecución. Sin `_meta/` → rojo
  sugiriendo `oc init`.
- core-generation (ADDED): `core.generation.profile_merger` con
  `detectar_duplicados(perfiles_dir)` y `fusionar_perfiles(grupo)`; ambas
  funciones de solo lectura (no escriben ni borran archivos).

## Capabilities

### New Capabilities
- None.

### Modified Capabilities
- `cli-layer`: nuevo requisito "the CLI MUST expose a merge-profiles command".
- `core-generation`: nuevo requisito "profile merging MUST detect and unify
  duplicated author profiles".

## Impact
- `cli/main.py`: comando `merge-profiles`
- `core/generation/profile_merger.py`: módulo nuevo (reutiliza
  `normalizar_autor`, `mergear_variantes` y `slugificar`)
- `tests/core/generation/test_profile_merger.py` y
  `tests/cli/test_merge_profiles.py`: nuevos
- `docs/commands.md`: regenerar (nuevo comando de primer nivel)
- Los perfiles existentes no cambian salvo con `--apply`
