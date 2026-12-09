## ADDED Requirements

### Requirement: the CLI MUST expose a detect-candidates command
`oc detect-candidates [--output <ruta>]` MUST take no positional arguments,
MUST NOT read `config.yaml` and MUST NOT call any LLM; it MUST delegate to
`core.query.detectar_candidatos(Path.cwd())` and MUST only write the JSON
output file. The default output path is `_meta/candidates.json`;
`--output <ruta>` overrides it and the parent directory MUST be created when
missing. The file MUST be a UTF-8 JSON array (`ensure_ascii=false`, indent 2)
of objects with the keys `origen`, `destino` and `señales` (the nested signal
object with its fixed key order). With at least one candidate the command MUST
print the green message `✓ N candidatos detectados y guardados en <ruta>`
(the path as typed by the user, `_meta/candidates.json` by default) and exit
0. With zero candidates it MUST print the yellow message
`No se encontraron candidatos` and exit 0 without creating or touching any
file. A missing project MUST exit 2 through the red `oc init` error, and no
document under `00_inbox/` or `10_docs/` MUST ever be modified.

#### Scenario: candidates are written to the default path
- **WHEN** the project holds a candidate pair and no `--output` is given
- **THEN** `_meta/candidates.json` contains the JSON array, the green
  `✓ 1 candidatos detectados y guardados en _meta/candidates.json` message is
  shown and the exit code is 0

#### Scenario: --output writes to a custom path
- **WHEN** `--output salida/candidatos.json` is given (parent missing)
- **THEN** the parent directory is created, the file is written there and the
  green message names that path

#### Scenario: no candidates warns in yellow without writing
- **WHEN** detection returns no pairs
- **THEN** the yellow `No se encontraron candidatos` message is shown, no file
  is created or modified and the exit code is 0

#### Scenario: an uninitialized project fails with oc init
- **WHEN** neither `00_inbox/` nor `10_docs/` exists
- **THEN** a red error tells the user to run `oc init` and the exit code is 2

#### Scenario: the command runs without config.yaml or an LLM
- **WHEN** the project has documents but no `config.yaml`
- **THEN** the candidates file is written and the exit code is 0

#### Scenario: documents are never modified
- **WHEN** the command runs successfully
- **THEN** every file under `00_inbox/` and `10_docs/` is byte-identical
