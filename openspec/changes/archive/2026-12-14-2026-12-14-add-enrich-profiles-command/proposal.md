# add-enrich-profiles-command

## Why
Las referencias de los perfiles de autor (`## Referencias`) se calculan solo al
generar el perfil. Cuando se ingieren documentos nuevos o se corrigen variantes
de nombre, el perfil queda desactualizado y el curador debe regenerarlo entero
(con LLM) solo para refrescar la lista de documentos que mencionan al autor.

`oc enrich-profiles` actualiza únicamente esa sección, sin LLM y sin tocar el
resto del perfil, contando menciones de la entidad **y de sus variantes** sobre
el corpus de documentos ingeridos.

## What Changes
- cli-layer (ADDED): nuevo comando `oc enrich-profiles [--apply]`; dry-run por
  defecto con una línea por perfil con cambios y exit 1, `--apply` escribe solo
  los perfiles que cambian y exit 0; sin `config.yaml` ni LLM.
- core-generation (ADDED): `core.generation.enrichment` con
  `contar_referencias` (un único patrón combinado entidad + variantes, con
  límites de palabra, sin doble conteo) y `aplicar_referencias` (reconstruye
  solo `## Referencias`, refresca contadores sin duplicar, preserva el resto del
  perfil byte a byte).
- Sin cambios en `buscar_menciones`, `mergear_variantes`,
  `renderizar_markdown` ni en los perfiles existentes hasta que el usuario
  ejecute el comando.

## Capabilities

### New Capabilities
- None.

### Modified Capabilities
- `cli-layer`: requisito nuevo "the CLI MUST expose an enrich-profiles command".
- `core-generation`: requisito nuevo "the core MUST count profile mentions and
  update references".

## Impact
- `core/generation/enrichment.py`: módulo nuevo (funciones puras, sin escrituras).
- `cli/main.py`: comando `enrich-profiles` (tras `merge-profiles`).
- `tests/core/generation/test_enrichment.py` y
  `tests/cli/test_enrich_profiles.py`: nuevos.
- `docs/commands.md`: regenerado con el comando nuevo.
- NO se modifican `core/generation/profile.py`, `core/generation/profile_merger.py`,
  `_meta/perfiles/` ni los esquemas.
