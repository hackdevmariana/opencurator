# llm-providers Specification

## Purpose
TBD - created by archiving change add-cli-layer. Update Purpose after archive.
## Requirements
### Requirement: OllamaProvider MUST complete prompts through the Ollama HTTP API
The provider MUST POST to `{base_url}/api/generate` with `model`, `prompt` and
`stream: false`, and MUST return the `response` field of the JSON payload. It
MUST accept an injected HTTP transport so it can be tested without network.

#### Scenario: successful generation returns the response text
- **WHEN** the Ollama API returns a payload with a `response` field (stubbed
  transport)
- **THEN** `generar(prompt)` returns that text

#### Scenario: unreachable server raises a clear error
- **WHEN** the HTTP request fails
- **THEN** an exception is raised instead of returning an empty string

### Requirement: the provider factory MUST build providers from config.yaml
`crear_llm(config)` MUST accept a typed `AppConfig`, resolve `config.llm.default_provider`
against `config.llm.providers`, and return an `LLMProvider` for supported
providers (currently `ollama`). It MUST raise a `ValueError` with a clear,
actionable message (mentioning `oc setup`) when the provider is unsupported,
disabled, or the configuration is unusable, and MUST never return `None`.

#### Scenario: ollama provider is instantiated from nested config
- **WHEN** config sets `llm.default_provider: ollama` with an enabled `ollama`
  provider entry including `model` and `base_url`
- **THEN** an `OllamaProvider` is returned configured with that model and base URL

#### Scenario: unsupported provider is rejected with an actionable message
- **WHEN** config selects a provider that is not supported
- **THEN** `ValueError` is raised and its message tells the user to run `oc setup`

#### Scenario: missing or disabled provider is rejected
- **WHEN** the default provider is disabled or missing from `providers`
- **THEN** a clear `ValueError` is raised instead of returning `None`

