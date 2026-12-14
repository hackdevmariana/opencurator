# add-skip-existing-to-generate-profile

## Why
`--force` sobrescribe el perfil existente con un esqueleto vacío (preserva solo
variantes). Al procesar un lote de ~50 autores no normalizados, el curador
necesita relanzar la creación de perfiles sin destruir los que ya tienen
contenido curado. Hoy no hay forma de decir "créalo solo si no existe".

## What Changes
- cli-layer (MODIFIED): `generate profile` acepta `--skip-existing` (alias
  `--if-missing`): operación "asegurar que el perfil existe". Si el destino no
  existe, crea el esqueleto standalone (sin búsqueda de menciones, sin LLM, sin
  `config.yaml`; aplica `--variantes`/`--auto-variantes` si se dan). Si existe,
  no escribe nada, imprime el aviso amarillo
  `Perfil <entidad>: ya existe, omitido.` y sale con exit 0. Gana sobre
  `--force`. No relaja precondiciones: slug inválido y proyecto sin init siguen
  en exit 2.

## Capabilities

### New Capabilities
- None.

### Modified Capabilities
- `cli-layer`: requisito "the CLI MUST expose a generate command group".

## Impact
- `cli/main.py`: flag `--skip-existing`/`--if-missing` y rama de skip/unión con
  la rama standalone de `--force`
- `tests/cli/test_generate_profile.py`: 7 tests nuevos
- Sin cambios en `core/`, `schemas/` ni `docs/commands.md` (los flags no se
  documentan en el docstring regenerado)
- Sin precondiciones de archivado: ningún change abierto modifica este requisito
