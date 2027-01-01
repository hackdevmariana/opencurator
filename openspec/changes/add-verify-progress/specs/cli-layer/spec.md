## ADDED Requirements

### Requirement: oc verify MUST render a progress indicator on stderr
When `oc verify` runs in external verification mode (no positional documento without external flags), the CLI MUST render per-file progress to **stderr** while verification is running, so stdout remains reserved for avisos, the results table, and the final status line.

For each progress update the rendered line MUST match this format exactly:
- `Resolviendo X/Y: <entidad>...` during entity resolution (Pass 1 + Pass 2), or
- `Aplicando X/Y: <entidad>...` during the apply phase.
- For a file with a frontmatter `obras` list being verified in the apply phase, the line MUST include the obras sub-counter: `Aplicando X/Y: <entidad> (obras k/N)...` (k = obras processed so far, N = verifiable obra entries).

`X/Y` uses the processable-file count `Y` defined by core verification (frontmatter parseable + recognized tipo, after `--entity` filtering); `Resolviendo` is monotonic across Pass 1 then Pass 2 and ends at `Y/Y`; `Aplicando` restarts at `1/Y` and ends at `Y/Y`. The entity name MUST be the same name shown in the final results table (frontmatter `entidad`, fallback to file stem).

Rendering rules:
- **TTY (stderr is a terminal):** updates replace the current line in place; at most one progress line is visible at a time. On completion or on error, the current progress line MUST be finalized with a newline before any subsequent output so avisos/table/errors start on a fresh line.
- **Non-TTY (piped/redirected/tests):** each update is a complete newline-terminated plain-text line with no carriage return and no ANSI escape codes.
- **Truncation:** the line MUST fit the effective console width. Only the entity name segment may be shortened; shortening MUST be word-boundary aware where possible and end with `…`. The `<etapa> X/Y:` prefix and the `(obras k/N)` suffix MUST never be truncated.
- Progress MUST be shown in both dry-run and `--apply` modes, and MUST NOT be shown when `Y = 0`. Progress MUST NOT appear in vigencia mode.

#### Scenario: external verification shows per-file progress on stderr
- **WHEN** the user runs `oc verify --apply` (or dry-run) over N processable files
- **THEN** stderr contains `Resolviendo` lines advancing to `N/N` and `Aplicando` lines advancing to `N/N` with the processed entity names, and stdout contains the table and final status line with no progress lines

#### Scenario: dry-run and apply show identical progress
- **WHEN** the same project is verified in dry-run and then with `--apply`
- **THEN** the progress line sequence (etapa, counters, entity names, obras sub-counters) is identical

#### Scenario: single file shows 1/1
- **WHEN** exactly one processable file is verified
- **THEN** progress shows `Resolviendo 1/1: <entidad>...` and `Aplicando 1/1: <entidad>...`

#### Scenario: no processable files produces no progress
- **WHEN** there are no processable targets (or `--entity` matches none)
- **THEN** no progress lines are emitted and the existing yellow no-results message and exit 0 behavior are unchanged

#### Scenario: non-TTY output is plain lines
- **WHEN** progress is rendered to a non-TTY stream (e.g., CliRunner/tests or a pipe)
- **THEN** each update is a newline-terminated line with no `\r` and no ANSI escape codes

#### Scenario: TTY output is replaced in place and finalized
- **WHEN** progress is rendered to a TTY
- **THEN** successive updates replace the current line and the final progress line is terminated with a newline before avisos, the table, or an error line is printed

#### Scenario: long entity name is truncated without losing the counter
- **WHEN** an entity name would make the progress line exceed the console width
- **THEN** the entity name is shortened with a word-boundary-aware `…` truncation so the line fits, while the `<etapa> X/Y:` prefix and any `(obras k/N)` suffix remain intact

#### Scenario: obras sub-counter appears only for files with obras in apply
- **WHEN** a file with a frontmatter `obras` list is processed in the apply phase
- **THEN** its apply lines show `(obras 0/N)` then advance to `(obras N/N)` as obras are processed; a file without obras shows no `(obras ...)` suffix and resolution lines never show it

#### Scenario: vigencia mode is unaffected
- **WHEN** the user runs `oc verify <documento>` in vigencia mode (no external-verification flags)
- **THEN** no progress indicator is rendered and the output is unchanged

### Requirement: oc verify MUST accept --quiet to suppress progress and warnings
The `oc verify` command MUST accept a `--quiet` flag in external verification mode. When `--quiet` is set, the CLI MUST suppress progress lines and MUST suppress all yellow `Aviso:` lines produced from verification warnings. `--quiet` MUST NOT suppress red `Error:` messages (exit 2), the no-results/no-match status message, the results table, or the final status line (`✓ Verificación aplicada: ...` / `Dry-run: ...`). `--quiet` MUST have no effect on vigencia mode.

#### Scenario: --quiet suppresses progress and avisos but keeps the contract
- **WHEN** the user runs `oc verify --apply --quiet` over processable files that would produce avisos
- **THEN** no progress lines and no `Aviso:` lines are emitted, but the results table and the final status line are printed and the exit code is 0

#### Scenario: --quiet keeps errors visible
- **WHEN** `oc verify --quiet` fails with an execution error
- **THEN** the red `Error:` message is printed and the exit code is 2

#### Scenario: --quiet keeps the no-results message
- **WHEN** the user runs `oc verify --quiet` with no processable targets
- **THEN** the existing yellow no-results message is printed and the exit code is 0

#### Scenario: --quiet does not affect vigencia mode
- **WHEN** the user runs `oc verify <documento> --quiet` in vigencia mode
- **THEN** the command behaves as before (the flag has no effect on vigencia output)
