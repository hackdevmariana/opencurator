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
`crear_llm(config)` MUST return an `LLMProvider` for the configured
`llm.provider` value and MUST raise `ValueError` for unknown providers.

#### Scenario: ollama provider is instantiated from config
- **WHEN** config sets `llm.provider: ollama`
- **THEN** an `OllamaProvider` is returned

#### Scenario: unknown provider is rejected
- **WHEN** config sets an unknown provider name
- **THEN** `ValueError` is raised

