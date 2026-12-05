## Context

The CLI is the first user-facing layer of OpenCurator. It must stay thin: it
performs file I/O and console output, and delegates all conversion, metadata
extraction and assembly to `core.ingestion`. Three decisions shape this design:
Ollama as the first concrete LLM provider, a `pyproject.toml` console script,
and wiring of `procesamiento`/`generacion` into `ingest`.

## Goals / Non-Goals

**Goals**
- Provide `oc init`, `oc ingest pdf`, `oc ingest url`, `oc validate`.
- Keep business logic out of the CLI.
- Render every core exception as a red message without tracebacks.
- Give `ingest` a working default provider (Ollama) configured via `config.yaml`.

**Non-Goals**
- OpenRouter or other providers, scheduler, HTTP API, database persistence.
- Prompt tuning or token accounting.

## Decisions

### Frontmatter parsing lives in the schema
`DocumentoMetadata.desde_markdown` is a classmethod that reads the leading
`---` block, parses it with `yaml.safe_load` and validates it with
`model_validate`. Missing frontmatter or invalid YAML raise `ValueError`;
field-level errors surface as Pydantic `ValidationError`. This keeps `validate`
free of parsing logic and makes the reader the exact inverse of `to_markdown`.

### `ensamblar_documento` accepts optional traceability blocks
`procesamiento` and `generacion` are accepted as plain dicts and inserted into
the model payload so Pydantic validates them (invalid dicts raise
`ValidationError`). The CLI only builds the dicts from what it knows: the
conversion tool, the UTC timestamp, and the provider/model from `config.yaml`.

### `calcular_hash_archivo` lives in core
The SHA-256 of the original PDF bytes is provenance data, not CLI logic, so a
helper in `core.ingestion.assembler` computes it. The CLI calls it to fill
`fuente_original.hash_original`.

### OllamaProvider wraps transport errors
`OllamaProvider` posts to `{base_url}/api/generate` with `stream: false` and
returns the `response` field. `httpx.HTTPError` is wrapped as a `ValueError`
with a clear message and a payload without `response` also raises `ValueError`,
so the CLI can catch the three documented exception types (`OSError`,
`ValidationError`, `ValueError`) and nothing else. The HTTP client is injectable
so tests use `httpx.MockTransport` and never touch the network.

### Error handling decorator
A `_manejar_errores` decorator wraps every command: it catches `OSError`
(includes `FileNotFoundError`), `ValidationError` and `ValueError`, prints
`rich.print("[red]Error:[/red] <message>")` and raises `typer.Exit(code=2)`.
`validate` catches per-file errors itself so invalid documents yield exit 1,
while a missing project still yields exit 2.

### Exit codes
`0` success, `1` `validate` found invalid documents, `2` execution error
(missing file, uninitialized project, provider failure, usage error).

### Console width in tests
Rich wraps lines at 80 columns when stdout is not a TTY, which would split the
71-character hash. Tests set `COLUMNS=200`, keeping assertions on the full hash
stable.

## Risks / Trade-offs

- `pip install -e .` needs the build backend (`setuptools`), which is not in the
  venv; if it cannot be downloaded, fall back to `python -m cli`. Tests do not
  depend on the installation.
- `config.yaml` is minimal; richer provider settings (timeouts, temperature)
  are future work.
