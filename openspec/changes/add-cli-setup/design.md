## Context

La CLI fue archivada con una configuración plana (`llm.provider/model/base_url`),
pero la configuración real esperada es anidada y multi-provider. Esto rompe
`crear_llm` y deja al usuario sin una ruta guiada para configurar su LLM.

## Goals / Non-Goals

**Goals**
- Tipar `config.yaml` con Pydantic (`AppConfig/LLMConfig/ProviderConfig`).
- Eliminar `None` silenciosos: cada fallo de configuración es un error con acción
  correctiva.
- `oc setup` genera la config anidada detectando Ollama y preguntando al usuario.

**Non-Goals**
- Implementar providers OpenRouter/OpenAI (solo se genera su config).

## Decisions

### Modelos Pydantic con `extra="forbid"`
`ProviderConfig` (`enabled`, `model`, `base_url?`, `api_key_env?`),
`LLMConfig` (`default_provider`, `providers: dict[str, ProviderConfig]`) con
validador que exige que `default_provider` exista y esté habilitado, y
`AppConfig(version, llm)`. `extra="forbid"` mantiene la convención del repo y
detecta claves mal escritas.

### `load_config` retorna `AppConfig` o error accionable
Si falta `config.yaml` → `FileNotFoundError("... Ejecuta 'oc init' y luego
'oc setup' para configurarlo.")`. Si el YAML no valida → `ValueError("'config.yaml'
inválido: ...")` envolviendo el `ValidationError`. Ninguna ruta devuelve `None`.

### Factory tipada y mensajes de oro
`crear_llm(config: AppConfig)` resuelve `default_provider` (ya validado por el
modelo), construye `OllamaProvider` y lanza `ValueError` accionable para
providers aún no soportados o deshabilitados (mencionando `oc setup`).
`_generacion` lee `config.llm.default_provider` y `providers[prov].model`.

### `init` y `setup`
`init` escribe un `config.yaml` anidado por defecto (ollama + `qwen2.5:7b`) — así
el proyecto queda usable y coherente con el schema. `setup` es interactivo:
detecta `ollama` (`shutil.which`) y lista modelos (`ollama list`, best-effort,
timeout, nunca rompe), pregunta con `typer.confirm`/`typer.prompt`, permite
configurar una API externa (OpenRouter/OpenAI) guardando `api_key_env`, y
reescribe `config.yaml` previo confirmación. Declinar la sobrescritura → exit 0.

### Defaults de URL y modelos
Ollama: `http://localhost:11434`. OpenRouter: `https://openrouter.ai/api/v1`.
OpenAI: `https://api.openai.com/v1`. Modelos recomendados por detección:
`qwen2.5`, `llama3`.

## Risks / Trade-offs

- `ollama list` puede no estar disponible o tardar: se captura cualquier error y
  se continúa sin modelos (solo sugerencias por defecto).
- Ofrecer OpenRouter/OpenAI en `setup` sin implementación HTTP crea una ruta que
  falla después: mitigado por el mensaje claro "aún no está soportado" de la
  factory (confirmado en alcance).