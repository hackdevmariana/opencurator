## ADDED Requirements

### Requirement: the CLI MUST expose a review-relations command
`oc review-relations [ruta]` MUST take one optional positional argument — the
path to a proposals JSON file, defaulting to `propuestas.json` in the working
directory — MUST NOT read `config.yaml` and MUST NOT make any LLM call. It MUST
first check the project and, when neither `00_inbox/` nor `10_docs/` exists,
MUST exit 2 through the red `oc init` error before touching the file. A
missing file MUST exit 2 through a red error naming the path, and a malformed
file MUST exit 2 through a red error as well; malformed means invalid UTF-8
JSON, a top-level value that is not an array, or an element that is not an
object with the string keys `origen`, `destino`, `tipo` and `justificacion`
and a numeric `confianza`.

An empty array MUST print the yellow message `No hay propuestas que revisar`
and exit 0 without modifying any file. Otherwise the command MUST process the
proposals in file order and, for each one, render a Rich panel showing
`origen → destino`, the `tipo`, the `confianza` with two decimals and the full
`justificacion`, then ask with `Prompt.ask` restricted to the choices `a`, `p`,
`r` and `s`:

- `a` Aceptar: create the relation with
  `añadir_relacion(Path.cwd(), origen, destino, tipo, nota=justificacion,
  origen_relacion="ia", estado_relacion="verificado")`;
- `p` Guardar como propuesta: the same call with
  `estado_relacion="propuesto"`;
- `r` Rechazar: write nothing and continue with the next proposal;
- `s` Salir: end the traversal keeping everything already decided.

When `añadir_relacion` returns `False` (the identical relation already exists
on the origin) the command MUST print a yellow warning naming the pair and
count it as `ya existente` without failing and without counting it as accepted
or saved. Any `FileNotFoundError` or `ValueError` raised by the write (unknown
document, self-link, invalid `tipo`) MUST surface as the usual red error with
exit code 2. After the last proposal, or on `s`, the command MUST print the
green summary `✓ N aceptadas, M guardadas como propuesta, K rechazadas, J ya
existentes` — labels always plural — and exit 0. Only the frontmatter of the
origins of accepted or saved relations MUST be modified; every other file MUST
remain byte-identical.

#### Scenario: accepting writes a verified AI relation
- **WHEN** the proposals file holds one proposal and the user answers `a`
- **THEN** the origin document gains a relation with origen `ia`, estado `verificado` and nota equal to the proposal's `justificacion`, the green summary shows `1 aceptadas` and the exit code is 0

#### Scenario: saving parks the relation as a proposal
- **WHEN** the user answers `p` for a proposal
- **THEN** the stored relation has estado `propuesto` (and origen `ia`), the summary counts it as guardadas and the exit code is 0

#### Scenario: rejecting writes nothing
- **WHEN** the user answers `r` for a proposal
- **THEN** no file is modified, the summary counts it as rechazadas and the exit code is 0

#### Scenario: an existing relation counts as already present
- **WHEN** the origin already holds the same destino and tipo and the user answers `a`
- **THEN** a yellow warning names the pair, the summary counts it among the ya existentes, no second entry is written and the exit code is 0

#### Scenario: a missing proposals file fails with exit 2
- **WHEN** the given path (or the default `propuestas.json`) does not exist
- **THEN** a red error names the path and the exit code is 2

#### Scenario: a malformed proposals file fails with exit 2
- **WHEN** the file is not valid JSON, is not an array, or an element lacks one of the five keys or has a non-numeric `confianza`
- **THEN** a red error explains the problem and the exit code is 2

#### Scenario: an empty proposals file warns and exits 0
- **WHEN** the file contains `[]`
- **THEN** the yellow `No hay propuestas que revisar` message is shown, no file is modified and the exit code is 0

#### Scenario: salir keeps the decisions already made
- **WHEN** the user answers `a` for the first proposal and `s` for the second
- **THEN** only the first relation is written, the green summary counts just it, and the exit code is 0

#### Scenario: an uninitialized project fails with oc init
- **WHEN** neither `00_inbox/` nor `10_docs/` exists
- **THEN** the red `oc init` error is shown before the proposals file is read and the exit code is 2

#### Scenario: the command runs without config.yaml or an LLM
- **WHEN** the project has no `config.yaml`
- **THEN** the review completes normally and the exit code is 0
