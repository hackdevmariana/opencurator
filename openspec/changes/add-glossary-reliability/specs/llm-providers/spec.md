## MODIFIED Requirements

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
