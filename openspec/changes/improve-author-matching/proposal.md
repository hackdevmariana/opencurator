## Why

`oc generate profile` no encuentra obras en los metadatos cuando el nombre del
autor varía en formas comunes: iniciales del segundo nombre ("Murray N.
Rothbard" frente a "Murray Rothbard") o partículas ("Ludwig von Mises" frente a
"Ludwig Mises"). El matching actual compara subcadenas tras quitar tildes y
mayúsculas, así que esas variantes no coinciden; la búsqueda de menciones sufre
el mismo problema.

## What Changes

- Nueva `_normalizar_autor(nombre)` que pasa a minúsculas, quita tildes,
  elimina iniciales intermedias y partículas (`von`, `de`, `del`, `la`, `el`,
  `y`, `van`, `der`, `los`, `las`) y colapsa espacios. Solo se usa para
  comparar; nunca altera los nombres mostrados.
- `extraer_obras_de_metadatos` compara ambos lados con `_normalizar_autor` y
  exige que los tokens de la entidad sean un subconjunto de los del autor.
- `_compilar_patron` (búsqueda de menciones) admite iniciales y partículas
  entre los tokens de la entidad y trata guiones y espacios como equivalentes.

## Capabilities

### New Capabilities
- Ninguna.

### Modified Capabilities
- `core-generation`: requisito de búsqueda de menciones (tolerancia a
  iniciales, partículas y guiones) y requisito de obras desde metadatos
  (normalización de autores).

## Impact

- Modificados: `core/generation/profile.py`,
  `tests/core/generation/test_profile.py`.
- Sin cambios de esquema, dependencias ni formato de salida.
- Los perfiles existentes no se migran; se regeneran al ejecutar el comando.
