# add-profile-packaging

## Why
Un perfil tiene dos capas: la "universal" (entidad, variantes, resumen, obras)
y la "local" (referencias a documentos de esa wiki). Copiar un perfil tal cual
a otra wiki federada rompe los enlaces de las referencias. Se necesita exportar
solo la capa universal para que la wiki destino la enriquezca con su propio
corpus.

## What Changes
- cli-layer (ADDED): `oc export profiles [nombres...] | --all
  [--strip-references] [--output <ruta>]` empaqueta perfiles en un `.tar.gz`
  con `manifest.json`; vacía `## Referencias` con placeholder con
  `--strip-references`. `oc import profiles <archivo.tar.gz>` extrae en
  `_meta/perfiles/` sin sobrescribir: los existentes se fusionan (variantes y
  obras, gana lo local; cuerpo y referencias locales intactos). Sin LLM ni
  `config.yaml`; all-or-nothing en errores.
- core-generation (ADDED): `core/generation/packaging.py` con
  `empaquetar_perfiles(rutas, output, strip_refs)` y
  `desempaquetar_perfiles(archivo, destino)` (escritura designada en core).

## Capabilities

### New Capabilities
- None.

### Modified Capabilities
- None.

### Added Capabilities
- `cli-layer`: requisitos "the CLI MUST expose an export profiles command" y
  "the CLI MUST expose an import profiles command".
- `core-generation`: requisito "the core MUST package and unpackage profiles".

## Impact
- `core/generation/packaging.py`: nuevo módulo (tar + manifest + merge)
- `cli/main.py`: subcomando `profiles` en `export_app` y grupo `import`
- `tests/core/generation/test_packaging.py` y
  `tests/cli/test_profile_packaging.py` (basenames únicos)
- `docs/commands.md`: se regenera (los comandos nuevos aparecen en el doc)
- Sin cambios en `schemas/`; sin dependencias nuevas (tarfile es stdlib)
