## MODIFIED Requirements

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