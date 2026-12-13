# Design: improve-rename-pdfs-accuracy

## Context
`rename-pdfs` extrae autor y título con el LLM (`extraer_metadatos_pdf`) y
normaliza el autor contra los perfiles del proyecto
(`normalizar_autor_desde_perfiles`). En uso real aparecen dos fallos:

- PDFs cuyo nombre ya contiene el autor (`Ajamian - Rothbard.pdf`,
  `Mueller - Menger.pdf`) se extraen con el autor citado/famoso porque la pista
  del prompt actual («si menciona un autor famoso… ese es probablemente el
  autor») premia la fama sobre el nombre del fichero.
- Perfiles con entidad completa (`Anaxágoras de Clazomene`, `Terry L.
  Anderson`) no se aplican cuando el LLM devuelve solo parte del nombre
  (`Anaxágoras`, `Anderson`): el match es exacto.

## Decisions

1. **Prompt con regla CRITICAL**: se sustituye el bloque `PISTA` por la regla
   verbatim `CRITICAL: Extract the AUTHOR who wrote the document, not the
   subject discussed. If the filename suggests an author (e.g., 'Mueller -
   Menger.pdf'), the author is Mueller. If unsure, return empty fields rather
   than guessing.` y se incluye el stem de `ruta` como contexto. Las cinco
   reglas existentes se conservan. Razón: el proveedor expone un único
   `generar(prompt)` (sin system/user separados) y la pista anterior
   contradecía el objetivo.
2. **Orden de resolución del normalizador**: (a) match exacto contra
   `entidad`/`variantes` en orden alfabético (primero gana, sin cambios);
   (b) solo si no hay exacto, fallback por subcadena **únicamente sobre
   `entidad`** en ambas direcciones; (c) la clave contenida debe tener
   `min(len(autor), len(entidad)) >= 5` — si A ⊆ B, la subcadena común más larga
   es la contenida, así que la regla equivale a «subcadena ≥ 5 caracteres»;
   (d) exactamente un candidato → su `entidad`; varios → `None` (ambigüedad);
   ninguno → `None`.
3. **`_clave` intacta**: NFKD → ASCII → minúsculas → espacios colapsados, sin
   limpiar puntuación. Los casos objetivo (`Anaxágoras`, `Anderson`) no lo
   necesitan y tocarlo alteraría el match exacto, fuera de alcance.
4. **Sin cambios de CLI/perfiles**: el `None` del fallback ambiguo cae en el
   aviso existente «Autor no normalizado» de `rename-pdfs`; no se añaden flags
   ni se escribe nada.

## Risks / Trade-offs
- **Falsos positivos por subcadena**: un apellido corto puede caer dentro de
  varias entidades; el umbral de 5 caracteres y la regla de unicidad lo
  convierten en `None` (visible y corregible) en lugar de un nombre erróneo.
- **Ambigüedad frecuente**: con muchos perfiles que compartan apellidos, el
  fallback devolverá `None` más a menudo; es preferible a un rename silencioso
  incorrecto (filosofía «el modelo propone, el código valida, el humano cura»).
- **El prompt no garantiza la salida del modelo**: un LLM que ignore la regla
  sigue produciendo `ErrorExtraccion`/nombre sin normalizar, nunca una
  persistencia incorrecta; los tests fijan el contrato del prompt, no el
  acierto del modelo.
- Los escenarios MODIFIED dependen de los headers actuales de
  `openspec/specs/core-extraction/spec.md` (verificados con `grep "^###"`).
