## Why

La configuración que genera `oc init` (plana: `llm.provider/model/base_url`) no
coincide con la estructura anidada que la CLI y el usuario esperan
(`llm.default_provider` + `llm.providers.<nombre>.*`). Esto hace que
`crear_llm` devuelva `None`/proveedor desconocido al ingerir, y no existe un
flujo guiado para configurar el LLM ni detectar Ollama en la máquina.

## What Changes

- Tipar la configuración como modelos Pydantic (`AppConfig`, `LLMConfig`,
  `ProviderConfig`) y validar con `model_validate` al cargar `config.yaml`
  (`extra="forbid"`, `default_provider` debe existir y estar habilitado).
- Reemplazar el `config.yaml` plano por la estructura anidada con
  `default_provider` y `providers`.
- Actualizar `_generacion` y `crear_llm` para leer la estructura tipada y
  emitir mensajes accionables (que mencionan `oc setup`) en lugar de `None`.
- Añadir `oc setup`: detecta Ollama en `PATH` (`shutil.which`), lista modelos
  (`ollama list`, best-effort), pregunta al usuario (`typer.confirm`/`prompt`)
  si usar Ollama local o una API externa (OpenRouter/OpenAI) y escribe el
  `config.yaml` anidado. (Los providers externos solo se configuran; su
  implementación HTTP queda para otro cambio).
- Regla de oro: la CLI falla con mensajes claros y accionables, nunca con `None`
  silencioso.

## Capabilities

### New Capabilities
- Ninguna (amplía capacidades existentes).

### Modified Capabilities
- `cli-layer`: `init` escribe la config anidada por defecto y se añade el comando
  `setup` para reconfigurar interactivamente.
- `llm-providers`: la factory resuelve el `default_provider` sobre la estructura
  tipada y emite errores claros.

## Impact

- Modificados: `cli/config.py` (reescrito), `cli/main.py` (`_generacion`, `init`,
  `setup`), `cli/llm.py` (factory tipada).
- Tests: `tests/cli/test_config.py` (nuevo), `tests/cli/test_setup.py` (nuevo),
  actualización de `tests/cli/test_cli.py` y `tests/core/llm/test_ollama.py`.
- Sin nuevas dependencias. Fuera de alcance: providers HTTP de OpenRouter/OpenAI.