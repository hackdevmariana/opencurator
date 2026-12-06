## Why

Dos problemas de duplicación quedan sin resolver. En los perfiles, la misma obra
aparece dos veces cuando el LLM y los metadatos usan títulos en idiomas
distintos ("LA ÉTICA DE LA LIBERTAD" junto a "The Ethics of Liberty"), porque la
combinación actual solo deduplica por slug exacto. En la biblioteca, ingerir el
mismo texto dos veces crea documentos distintos con el mismo `hash_cuerpo` y no
hay forma guiada de decidir cuál conservar.

## What Changes

- Nueva `deduplicar_obras(obras, llm)` en `core/generation/profile.py`: con 5 o
  más obras hace una llamada al LLM que detecta traducciones del mismo libro
  (`{"duplicados": [["título1", "título2"], ...]}`) y conserva una sola entrada
  por grupo, prefiriendo `origen: metadatos` sobre `origen: ia`. Con menos de 5
  obras no llama al LLM. Un fallo del LLM o un JSON inválido deja la lista
  intacta y avisa de forma no fatal (amarillo, sin cambiar el exit code).
- Se llama en `generar_secciones` tras combinar las obras de metadatos y las del
  LLM, antes de renderizar, tanto en modo normal como en `--quick`.
- Nuevo comando `oc deduplicate`: agrupa los `.md` de `00_inbox/` y `10_docs/`
  por `hash_cuerpo` y, por cada grupo de 2 o más, permite elegir con Rich qué
  archivo conservar (los demás se eliminan). `--remove-oldest` conserva el más
  antiguo sin preguntar; `--dry-run` solo muestra el plan. Sin TTY se comporta
  como `--remove-oldest`. Resumen final:
  `Eliminados: N archivos · Conservados: M archivos`.

## Capabilities

### New Capabilities
- Ninguna.

### Modified Capabilities
- `core-generation`: deduplicación semántica de obras del perfil.
- `cli-layer`: nuevo comando `deduplicate` y códigos de salida asociados.

## Impact

- Modificados: `core/generation/profile.py`, `cli/main.py`,
  `tests/core/generation/test_profile.py`, `tests/cli/test_deduplicate.py`
  (nuevo).
- Sin cambios de esquema ni dependencias: Rich 15 no incluye `RadioList`, así
  que la selección usa `Panel` + `rich.prompt.Prompt.ask` numerado (testable con
  `CliRunner`).
- No se migran datos: los perfiles se regeneran y `deduplicate` actúa solo sobre
  archivos existentes.
