# fix-relation-justification-titles

## Why
In `oc analyze-relations --candidates` the LLM often echoes its own prompt
labels, so curators read justifications like "Documento A apoya a Documento B
porque..." — meaningless when several pairs are on screen. The real titles
already live in the document schema, so the labels can be rewritten without
any extra LLM call or prompt change.

## What Changes
- Post-process the recovered `justificacion` in candidate mode of
  `analizar_relaciones`: replace the literal strings `Documento A` and
  `Documento B` with the origin and destination document titles (resolved with
  `leer_metadatos`) before the `RelacionPropuesta` is built (core-generation).
- The default whole-library mode is untouched, and no command or flag is added.
