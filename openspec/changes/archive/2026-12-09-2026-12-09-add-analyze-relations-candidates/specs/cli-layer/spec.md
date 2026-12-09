## MODIFIED Requirements

### Requirement: the CLI MUST expose an analyze-relations command
`oc analyze-relations [--min-confianza <float>] [--output <ruta>] [--candidates] [--candidates-file <ruta>]` MUST take no
positional arguments; it MUST read `config.yaml` (`load_config`)
and build the provider with `crear_llm`, MUST delegate the whole analysis to
`core.generation.relations.analizar_relaciones(Path.cwd(), llm,
min_confianza=..., candidatos=..., progreso=...)` and MUST NOT create, modify
or delete any document.

Without `--candidates` it MUST call `analizar_relaciones` with `candidatos=None`
exactly as before (a single whole-library LLM call). With `--candidates` it
MUST read the candidate list from `_meta/candidates.json`, or from the path
given with `--candidates-file <ruta>` — which enables candidate mode on its
own and takes precedence when both flags are passed. That file MUST be a UTF-8
JSON array of objects with the keys `origen`, `destino` and `señales` as
written by `oc detect-candidates`, parsed into `ParCandidato` records; a
missing file MUST exit 2 through a red error naming the path and telling the
user to run `oc detect-candidates` first, and a malformed file MUST exit 2
through a red error. In candidate mode the parsed list MUST be passed to
`analizar_relaciones` together with a `progreso` callback that prints one line
`Analizando candidato <i>/<n>...` before each candidate is analysed. An empty
candidates file MUST result in zero LLM calls and fall through to the yellow
no-proposals message with exit 0.

A missing project MUST exit 2 through the red `oc init` error; a missing or
invalid `config.yaml`, an `--min-confianza` outside `[0.0, 1.0]`, an LLM
provider failure and an unparseable LLM answer MUST each exit 2 through a red
error (provider failures wrapped as `Fallo al analizar relaciones: ...`). On a
run with proposals and no `--output` it MUST render a Rich table with the
columns `Origen`, `Destino`, `Tipo`, `Confianza` (two decimals) and
`Justificación` and exit 0. With `--output <ruta>` it MUST instead write a
UTF-8 JSON array of objects with the fields `origen`, `destino`, `tipo`,
`justificacion` and `confianza` (`ensure_ascii=false`, indent 2), print a green
confirmation naming the file and exit 0. When no proposal survives the filters
it MUST print the yellow message `No se encontraron relaciones con confianza
>= <umbral>` (the effective threshold) and exit 0; with `--output` the file is
still written (containing `[]`) before the confirmation.

#### Scenario: proposals render as a table
- **WHEN** the analysis returns two proposals and no `--output` is given
- **THEN** a table with the five columns is shown and the exit code is 0

#### Scenario: --output writes the JSON file
- **WHEN** `--output propuestas.json` is passed
- **THEN** the file contains the JSON array with the five fields, a green confirmation names it and the exit code is 0 (the table is not shown)

#### Scenario: no surviving proposals warns in yellow
- **WHEN** every proposal is filtered out (or the LLM returns none)
- **THEN** the yellow `No se encontraron relaciones con confianza >= 0.7` message is shown and the exit code is 0

#### Scenario: no proposals with --output still writes the file
- **WHEN** nothing survives and `--output` is given
- **THEN** the file contains `[]`, the yellow message and the green confirmation are shown and the exit code is 0

#### Scenario: an uninitialized project fails with oc init
- **WHEN** neither `00_inbox/` nor `10_docs/` exists
- **THEN** a red error tells the user to run `oc init` and the exit code is 2

#### Scenario: an invalid threshold fails with exit 2
- **WHEN** `--min-confianza 1.5` is passed
- **THEN** a red error explains the valid range and the exit code is 2

#### Scenario: a missing config.yaml fails with exit 2
- **WHEN** `config.yaml` does not exist
- **THEN** a red error mentions `oc init` and `oc setup` and the exit code is 2

#### Scenario: no document is ever modified
- **WHEN** the command runs successfully
- **THEN** every file under `00_inbox/` and `10_docs/` is byte-identical afterwards

#### Scenario: --candidates reads the default file
- **WHEN** `_meta/candidates.json` holds one pair and `--candidates` is passed
- **THEN** the proposal comes from that pair and the output contains `Analizando candidato 1/1`

#### Scenario: --candidates-file reads a custom path
- **WHEN** `--candidates-file otro.json` is passed without `--candidates`
- **THEN** candidate mode runs using that file

#### Scenario: a missing candidates file fails with exit 2
- **WHEN** `--candidates` is passed and `_meta/candidates.json` does not exist
- **THEN** a red error names the path and mentions `oc detect-candidates`, and the exit code is 2

#### Scenario: a malformed candidates file fails with exit 2
- **WHEN** the candidates file is not valid JSON or lacks `origen`/`destino`/`señales`
- **THEN** a red error explains the problem and the exit code is 2

#### Scenario: progress is displayed for each candidate
- **WHEN** the candidates file holds two pairs
- **THEN** the output contains `Analizando candidato 1/2` and `Analizando candidato 2/2`

#### Scenario: an empty candidates file warns without LLM calls
- **WHEN** the candidates file contains `[]`
- **THEN** the yellow no-proposals message is shown, no LLM call is made and the exit code is 0

#### Scenario: --candidates combines with --output
- **WHEN** `--candidates --output propuestas.json` is passed
- **THEN** the proposals from the candidate pairs are written to the file and the exit code is 0
