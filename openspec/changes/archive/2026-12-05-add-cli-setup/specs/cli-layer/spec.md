## MODIFIED Requirements

### Requirement: init MUST create the project structure and config.yaml
The command MUST create `00_inbox/`, `10_docs/`, `raw/` and `_meta/` plus a basic
`config.yaml` under the target route (default `.`), and MUST refuse to overwrite
an existing `config.yaml`. The generated `config.yaml` MUST use the nested LLM
structure with `version`, `llm.default_provider` and `llm.providers`, defaulting
to a local Ollama provider.

#### Scenario: empty directory is initialized
- **WHEN** `init` runs in an empty directory
- **THEN** the four folders and `config.yaml` exist, `config.yaml` defines
  `llm.default_provider` as `ollama` with an `ollama` entry under `llm.providers`,
  and the exit code is 0

#### Scenario: existing config.yaml is not overwritten
- **WHEN** `init` runs where `config.yaml` already exists
- **THEN** a red error is shown, `config.yaml` is unchanged and the exit code is 2

## ADDED Requirements

### Requirement: setup MUST interactively generate the LLM configuration
The `setup` command MUST guide the user to create a valid nested `config.yaml`
(selecting a provider and model) and MUST fail with clear messages instead of
producing an invalid or empty configuration. It MUST detect Ollama via
`shutil.which` and, when present, list local models with `ollama list` on a
best-effort basis (never crashing if the command fails).

#### Scenario: ollama detected produces a nested config
- **WHEN** `setup` runs, Ollama is detected and the user confirms using it
- **THEN** a `config.yaml` is written with `llm.default_provider: ollama` and a
  `providers.ollama` entry containing the chosen model and base_url, and the exit
  code is 0

#### Scenario: missing ollama is reported clearly and an external provider can be chosen
- **WHEN** `setup` runs and Ollama is not detected
- **THEN** a clear warning is shown and the user can still configure an external
  provider, producing a valid nested `config.yaml` and exit code 0

#### Scenario: existing config is not overwritten without confirmation
- **WHEN** `setup` runs where `config.yaml` already exists and the user declines
  overwriting
- **THEN** `config.yaml` is unchanged and the command exits 0

#### Scenario: the generated config is accepted by load_config
- **WHEN** `setup` writes `config.yaml`
- **THEN** `load_config()` validates it into an `AppConfig` with a default
  provider that exists in `providers`