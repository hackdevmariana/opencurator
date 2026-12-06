## Why

`oc generate glossary` sobre una base real (191 términos, 43 documentos) dejó 29
términos sin definir por tres causas: respuestas vacías del LLM, timeouts y
errores 500 de Ollama con contextos demasiado largos. Un solo fallo obliga a
regenerar los 191 términos, perdiendo el trabajo ya válido.

## What Changes

- Truncado del contexto por término a un máximo de 2000 caracteres antes de
  llamar al LLM (evita los 500 por contexto largo).
- Reintento único con contexto mínimo (solo títulos y resúmenes) cuando la
  definición vuelve vacía o con menos de 20 caracteres.
- `OllamaProvider`: timeout explícito de 60 s y un reintento automático con
  backoff de 2 s ante timeout o error 5xx; si el segundo intento falla, propaga
  la excepción.
- Nueva opción `oc generate glossary --retry-failed` que relee el glosario
  existente y regenera solo los términos con placeholder (más los nuevos),
  conservando las definiciones válidas.

## Capabilities

### New Capabilities
- Ninguna.

### Modified Capabilities
- `core-generation`: requisitos ADDED de truncado de contexto y reintento con
  contexto mínimo.
- `llm-providers`: requisito MODIFIED de `OllamaProvider` (timeout y backoff).
- `cli-layer`: requisito ADDED de reintento selectivo del glosario.

## Impact

- Modificados: `core/generation/glossary.py`, `core/llm/ollama.py`,
  `cli/main.py`, `tests/core/generation/test_glossary.py`,
  `tests/core/llm/test_ollama.py`, `tests/cli/test_generate_glossary.py`.
- Sin cambios de esquema, config ni dependencias nuevas (`time` es stdlib).
- El perfil (`generate profile`) se beneficia del reintento del provider pero su
  contexto no se trunca en este cambio.
