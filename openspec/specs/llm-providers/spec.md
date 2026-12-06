# llm-providers Specification

## Purpose
TBD - created by archiving change add-cli-layer. Update Purpose after archive.
## Requirements
### Requirement: OllamaProvider MUST complete prompts through the Ollama HTTP API
The provider MUST POST to `{base_url}/api/generate` with `model`, `prompt` and
`stream: false`, and MUST return the `response` field of the JSON payload. It
MUST accept an injected HTTP transport so it can be tested without network. It
MUST use a 60-second timeout and MUST retry once, after a 2-second backoff, when
the attempt fails with a timeout or an HTTP 5xx response. A second failure MUST
propagate as an exception; other HTTP errors (4xx) and connection errors MUST
NOT be retried.

#### Scenario: successful generation returns the response text
- **WHEN** the Ollama API returns a payload with a `response` field (stubbed
  transport)
- **THEN** `generar(prompt)` returns that text

#### Scenario: a 500 response is retried once
- **WHEN** the first request returns HTTP 500 and the second returns a valid
  payload
- **THEN** the provider waits 2 seconds, retries, and returns the response text

#### Scenario: a timeout is retried once
- **WHEN** the first request times out and the second returns a valid payload
- **THEN** the provider waits 2 seconds, retries, and returns the response text

#### Scenario: a persistent failure propagates
- **WHEN** both attempts fail with a timeout or a 5xx response
- **THEN** an exception is raised instead of returning an empty string

#### Scenario: an unreachable server raises a clear error
- **WHEN** the HTTP request fails with a connection error
- **THEN** an exception is raised immediately, without a retry

#### Scenario: client errors are not retried
- **WHEN** the request returns a 4xx response
- **THEN** an exception is raised after a single attempt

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

