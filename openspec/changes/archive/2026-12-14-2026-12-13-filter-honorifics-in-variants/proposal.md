# filter-honorifics-in-variants

## Why
`generar_variantes_automaticas` genera el apellido como el último token del
nombre: con "Roy A. Childs, Jr." eso produce la variante suelta `Jr.`, un falso
positivo peligroso que podría casar con cualquier otro autor que lleve ese
sufijo. La regla actual es correcta para apellidos reales ("D'Amato") pero no
distingue sufijos/honoríficos.

## What Changes
- core-generation (MODIFIED): `generar_variantes_automaticas` MUST ignorar un
  último token que sea honorífico (sin caer al penúltimo), generar el apellido
  compuesto con sufijo cuando aplica, calcular las variantes derivadas sin el
  sufijo y eliminar cualquier entrada suelta que coincida con un honorífico. La
  comparación de honoríficos es case-insensitive y tolera la ausencia del punto
  final.
- Sin cambios en la CLI, en `mergear_variantes`/`renderizar_markdown` ni en
  perfiles existentes: solo la función pura de generación.

## Capabilities

### New Capabilities
- None.

### Modified Capabilities
- `core-generation`: requisito "the profile variantes helpers MUST be pure
  functions".

## Impact
- `core/generation/profile.py`: constante de honoríficos bloqueados y ajuste de
  `generar_variantes_automaticas`.
- `tests/core/generation/test_profile.py`: nuevos casos; los existentes siguen
  en verde.
- NO se modifica `cli/main.py`, `mergear_variantes`, `renderizar_markdown`,
  `_meta/perfiles/` ni `docs/commands.md`.
