## Context

External verification (`verificar_terceros`, `core/verification.py`) processes files in three network-heavy phases: Pass 1 (resolve autor/concepto entities), Pass 2 (resolve obra entities), and an apply loop (verify frontmatter `obras` lists, enrich sources/quotes, optionally write). The CLI (`cli/main.py`, `verify`) currently prints only the post-run avisos, table and final status. For ~237 files this means minutes of silence.

Constraints (AGENTS.md): `core/` free of Rich/Typer/LLM/config; determinism; no new runtime deps; `httpx` already present; CLI is a thin adapter; don't touch vigencia path, prompts, schemas (unless strictly needed), mcp_server, cache/rate-limit logic. Specs English, tasks Spanish.

## Decisions

### D1 — Two-phase labeled counter (monotonic per phase)
- Format: `<etapa> X/Y: <entidad>...` where `<etapa>` is `Resolviendo` (Pass 1 + Pass 2, entity resolution) or `Aplicando` (apply loop).
- `Resolviendo`: one tick per resolved file, monotonic across Pass 1 then Pass 2, X goes 1..Y (ends Y/Y). Order: autor/concepto targets in targets order, then obra targets in targets order.
- `Aplicando`: restarts at 1/Y, one tick per file in targets order (same order as final table), ends Y/Y.
- Rationale: a single counter cannot cover all three phases without either silence or confusing resets (see proposal edge 1 / resolved Q1). Phase labels give continuous feedback and honest per-phase ETA. The apply phase carries the sub-counter (D5).

### D2 — Progress on stderr; stdout unchanged
- Progress lines go to **stderr**. Avisos, table, final status and errors stay on **stdout** unchanged.
- Rationale: guarantees stdout redirection stays clean (no interference with the table/contract) while TTY users still see progress; `2>&1` captures everything. (user Q2).

### D3 — `--quiet` flag and silence matrix
- New `--quiet` flag on `oc verify` (external mode). No short alias.
- Silences: (a) progress lines (stderr), (b) all yellow `Aviso: ...` lines (every `informe.avisos` entry rendered by the CLI).
- Never silences: red `Error: ...` (exit 2), no-results/no-match yellow status message, the results table, the final status line (`✓ Verificación aplicada: ...` / `Dry-run: ...`).
- No effect in vigencia mode (nothing to silence; success/error contract unchanged).
- Rationale: standard CLI `--quiet` (user A3): "el humano decide el nivel de ruido"; contract output always visible.

### D4 — Rich-aware truncation, counter never truncated
- The rendered line MUST fit the effective console width (TTY: real width; non-TTY: Rich default width, 80 columns unless overridden).
- Only the entity-name segment is shortened; shortening is word-boundary aware where possible and ends with `…` (Rich `overflow="ellipsis"` semantics). The `<etapa> X/Y:` prefix and the `(obras k/N)` suffix are never truncated.
- Truncation applies equally to TTY and non-TTY rendering (deterministic/testable). In non-TTY output the result is plain text (no ANSI).

### D5 — Obras sub-counter (apply phase only)
- For a file whose frontmatter contains a non-empty `obras` list, the apply-phase line includes `(obras k/N)` between entity and `...`: `Aplicando 45/237: Huerta de Soto (obras 12/30)...`.
- `N` = number of obra entries actually verified from the frontmatter list (entries with a non-empty `titulo`). `k` = obras processed so far for that file.
- Lifecycle per file (apply): emit `k=0` when the file's apply processing starts (before verifying obras), then emit on each k increment (1..N). The suffix remains at `(obras N/N)` until the file completes. A file with no obras never shows the suffix.
- Updates only when `k` changes (once per obra processed), never per HTTP/API call. This satisfies "not per API call" while giving intra-file feedback.
- Resolution phase lines never carry the sub-counter.

### D6 — Definition of Y (processable files)
- `Y` is the number of processable files: targets (`_meta/queue_drafts/*.md` then `_meta/perfiles/*.md`, sorted) after `--entity` filtering, that have parseable YAML frontmatter and a recognized `tipo` (`autor`, `obra`, `concepto`; missing `tipo` defaults to `concepto` per current behavior).
- Files without frontmatter and files with unrecognized `tipo` are excluded from `Y` and emit no progress events (they keep current behavior: aviso-after-run / silent skip).
- `Y = 0` → no progress output at all.

### D7 — Event emission points and determinism
- Core emits plain-data events via an optional hook (see D8). One event = (etapa, x, y, entidad, obras_k, obras_n) or an equivalent plain structure.
- Emission points:
  - Resolution: once per file when that file's resolution completes (after its `_resolver_entidad` result is recorded), in Pass 1 for autor/concepto files and in Pass 2 for obra files. A file with recognized tipo emits exactly one resolution event.
  - Apply: once per file when its apply processing begins (`k=0` if it has obras, else no obra fields) and once per obra processed (`k` increments), then the file is complete. Files without obras emit exactly one apply event.
- No events per HTTP call. No events for files outside `Y`. Order and counts are deterministic for the same inputs.

### D8 — Core stays pure; CLI renders
- `core/verification.py` gains an optional progress hook parameter (default `None`) to `verificar_terceros`. Hook receives plain data only; core imports no Rich/Typer and has no stdout/stderr side effects.
- Default `None` → byte-identical behavior and results (backward compatible; existing callers/tests unchanged).
- `cli/main.py` supplies a hook that renders to stderr (Rich Console bound to stderr, or equivalent) honoring TTY/non-TTY and D4 truncation. Under `--quiet` the CLI passes no hook and suppresses avisos.

## Output semantics

- Vigencia mode (`oc verify <documento>` with no external flags): untouched, no progress, no `--quiet` effect.
- The summary table, avisos (unless `--quiet`) and final status line print **after** `verificar_terceros` returns (current structure), so they never interleave with progress.
- On unexpected exception: the CLI finalizes/terminates the in-progress line (TTY) before the existing error handler prints the red `Error:` line; exit code remains 2.

## Affected files (implementation planning)

- `core/verification.py` — add optional hook + emit events at D7 points.
- `cli/main.py` — `--quiet` option; build renderer; pass hook unless quiet; gate avisos by quiet.
- `tests/core/test_verification_core.py` — P1–P12.
- `tests/cli/test_verify_cli.py` — P13–P28.
- `docs/commands.md` — regenerated.

## Test plan

### Core (event sequences)

- **P1** N processable files → N `Resolviendo` events (1..N) then N+ apply events covering all files (1..N), correct etapa/x/y/entidad.
- **P2** Resolution order = autor/concepto in targets order, then obra in targets order; apply order = targets order (matches table). Monotonic, ends Y/Y.
- **P3** `aplicar=False` and `aplicar=True` produce identical event sequences (same fixture).
- **P4** Zero targets → no events.
- **P5** File without frontmatter excluded from Y, no event; existing aviso preserved in informe.
- **P6** Unrecognized tipo excluded from Y, no event.
- **P7** `--entity` filter → Y equals matched processable files.
- **P8** Missing frontmatter `entidad` → event uses file stem.
- **P9** Two runs same fixture → identical event sequence (determinism).
- **P10** No hook (default) → results/avisos identical to today; existing tests pass unmodified.
- **P11** File with obras list (N obras): apply emits k=0 then k=1..N (N+1 obra-related updates) and no per-API-call extra events.
- **P12** File without obras: apply emits exactly one event for that file (no obras fields).

### CLI (rendering / stream / flag)

- **P13** Single file dry-run: stderr/output contains `Resolviendo 1/1: <entidad>...` and `Aplicando 1/1: <entidad>...`; exit 0; table present.
- **P14** Multi-file: contains `Resolviendo 1/N`, `Resolviendo N/N`, `Aplicando 1/N`, `Aplicando N/N`.
- **P15** No targets: no progress lines; existing yellow message; exit 0.
- **P16** `--apply` shows same progress as dry-run.
- **P17** Stream split: `res.stdout` has table/summary but no `Resolviendo`/`Aplicando`; `res.stderr` has progress lines. (click 8.5 exposes `res.stdout`/`res.stderr`.)
- **P18** Non-TTY: progress lines have no `\r` and no ANSI; each newline-terminated.
- **P19** Truncation: long entity name with narrow console width → line fits width, entity ends with `…`, `X/Y` (and obras suffix when present) intact; word boundary preserved where possible.
- **P20** Sub-counter rendered: file with obras shows `(obras 0/N)` / `(obras N/N)` in apply phase; file without obras never shows `(obras`.
- **P21** Vigencia mode: no progress lines; output unchanged.
- **P22** `--entity` N>1: `Y=N` in lines; filter warning still emitted (and appears in stdout when not `--quiet`).
- **P23** `--quiet`: no progress lines, no `Aviso:` lines; table + final status present; exit 0.
- **P24** `--quiet` with command error path: red error still shown, exit 2.
- **P25** `--quiet` no-results: no-results message still shown.
- **P26** `--quiet` has no effect on vigencia mode.
- **P27** Regression: all existing verify CLI/core tests pass unmodified.
- **P28** TTY rendering (forced-terminal console): successive updates contain `\r` / replace in place; on completion line is newline-terminated before subsequent output.

## Risks / mitigations

- **Phase semantics surprise** (resolution order groups by tipo): documented explicitly (D1/D7); counters remain monotonic and end at Y/Y per phase.
- **N>1 aviso under `--quiet`**: silenced by D3 (avisos = all `Aviso:` lines); the table discloses processed entities. Assumption A3 — confirm at approval.
- **Rich in core**: avoided by D8 (plain-data hook).
- **Test brittleness on ANSI/width**: P18/P19 assert plain text / width constraints under controlled console; non-TTY default width deterministic.
