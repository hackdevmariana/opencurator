# improve-rename-pdfs-accuracy

## Why
`rename-pdfs` sigue produciendo nombres erróneos en dos casos reales:

1. El prompt actual incluye una pista («si menciona un autor famoso, ese es
   probablemente el autor») que empuja al modelo a elegir al autor citado en
   lugar del autor del documento: un PDF `Ajamian - Rothbard.pdf` se propuso
   como `Rothbard` y un PDF `Mueller - Menger.pdf` como `Menger`. El stem del
   fichero ya se pasa al prompt, pero sin una regla explícita que lo
   interprete.
2. `normalizar_autor_desde_perfiles` solo acepta coincidencia exacta contra
   `entidad`/`variantes`: nombres como `Anaxágoras` no casan con el perfil
   `Anaxágoras de Clazomene` y `Anderson` no casa con `Terry L. Anderson`, así
   que el rename queda sin normalizar y el curador debe corregirlo a mano.

## What Changes
- core-extraction (MODIFIED): el prompt de extracción MUST incluir el stem del
  fichero como contexto y MUST instruir al modelo a extraer el AUTOR que
  escribió el documento, no el tema tratado, usando el nombre del fichero como
  pista cuando sugiere un autor y devolviendo campos vacíos si no está seguro.
- core-extraction (MODIFIED): la normalización de autores MUST mantener el
  match exacto (variantes incluidas, primero en orden alfabético) y, si no hay
  exacto, aplicar un fallback por subcadena sobre las `entidad` (en ambas
  direcciones, clave contenida de al menos 5 caracteres): un único candidato se
  devuelve, varios candidatos devuelven `None` (ambigüedad).
- Sin cambios de comportamiento del CLI, de los perfiles en `_meta/perfiles/`
  ni de los flags existentes.

## Capabilities

### New Capabilities
- None.

### Modified Capabilities
- `core-extraction`: requisitos "the core MUST extract PDF metadata with the
  LLM" y "author names MUST be normalized from project profiles".

## Impact
- `core/extraction/pdf_metadata.py`: nueva regla CRITICAL en el prompt y uso
  explícito del stem del fichero.
- `core/extraction/author_normalizer.py`: fallback por subcadena tras el match
  exacto (solo lectura, sin tocar `_clave`).
- `tests/core/extraction/test_pdf_metadata.py` y
  `tests/core/extraction/test_author_normalizer.py`: nuevos escenarios.
- NO se modifica `cli/main.py`, `_meta/perfiles/` ni `docs/commands.md`.
