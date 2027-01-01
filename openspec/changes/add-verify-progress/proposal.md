## Summary

Add a real-time progress indicator to the external-verification mode of `oc verify` (`core.verification.verificar_terceros`). When verifying many drafts/profiles (e.g., 237 files), the command emits one progress line per file per phase on **stderr** (`Resolviendo X/Y: <entidad>...` during resolution, `Aplicando X/Y: <entidad>...` during apply), with an optional intra-file obras sub-counter. A new `--quiet` flag suppresses progress and warning noise while keeping the output contract (table, final status, errors) intact. No LLM, no new runtime dependencies, no changes to vigencia mode.

## Motivation

External verification can take minutes on a vault of hundreds of files (network calls per file, rate-limited). Today the command produces no output until the whole run finishes, so the user cannot tell whether it is working, estimate duration, or see which entity is being processed (useful for debugging). A deterministic, per-file progress indicator on stderr gives that feedback without polluting stdout or changing the command's contract.

## Affected Files

Planning only (no code in FASE 1):

- `core/verification.py` — emit optional, per-file progress events from `verificar_terceros` (plain data, no Rich/Typer; default `None` preserves current behavior).
- `cli/main.py` — `--quiet` flag on `verify`; render progress on stderr (TTY in-place vs non-TTY lines); suppress avisos under `--quiet` per silence matrix.
- `tests/core/test_verification_core.py` — progress-event tests.
- `tests/cli/test_verify_cli.py` — rendering/stream/--quiet tests.
- `docs/commands.md` — regenerated (new `--quiet` flag).

Not affected: `schemas/`, prompts, `mcp_server/`, `core/ingestion/`, `core/query.py`, `pyproject.toml`, vigencia path of `oc verify`, cache/rate-limit/matching logic.

## Edge Cases

| # | Case | Decision |
|---|---|---|
| 1 | No targets / no processable files (`Y = 0`) | No progress output at all; existing yellow no-results message and exit 0 unchanged. |
| 2 | Single file | Still shows progress: `Resolviendo 1/1: ...` and `Aplicando 1/1: ...`. |
| 3 | Long entity name | Entity segment truncated to fit console width (word boundary where possible) with `…`; `<etapa> X/Y:` prefix and `(obras k/N)` suffix are never truncated. |
| 4 | Non-TTY (piped/redirected/tests) | One plain, newline-terminated line per update; no `\r`, no ANSI. |
| 5 | TTY | In-place line replacement; last line finalized with a newline before any subsequent output (avisos/table/error) so nothing is corrupted. |
| 6 | `--quiet` | Silences progress (stderr) and all yellow `Aviso:` lines (stdout); keeps red `Error:` (exit 2), no-results message, results table, and final status line. No effect in vigencia mode. |
| 7 | Dry-run and `--apply` | Identical progress sequences (network work happens in both). |
| 8 | Vigencia mode | No progress indicator; output unchanged. |
| 9 | `--entity` filter | `Y` = matched processable files; N>1 warning (an `Aviso:`) is emitted after the run and is therefore silenced by `--quiet` (table still shows what was processed). |
| 10 | File without frontmatter | Excluded from `Y`, no event; existing post-run aviso preserved (and subject to `--quiet` like other avisos). |
| 11 | Unrecognized `tipo` | Excluded from `Y`, no event, no new message (current silent skip). |
| 12 | Network failure inside a file | Existing per-file result; file still ticks once; run continues. |
| 13 | Unexpected exception mid-run | Progress line terminated, then red `Error:` on its own line; exit 2 unchanged. |
| 14 | Cache hits / `--refresh` | Same event sequence (events depend on files, not timing). |
| 15 | Slow file (many obras) | Line stays static except the obras sub-counter updates; no per-API-call updates. |

## Resolved Open Questions (from spec review)

1. **`--no-progress` flag?** → Yes, add `--quiet`. Silences progress + yellow avisos, but NOT red errors nor the final summary (table + final status always visible). (`--quiet` preferred over `--no-progress` as the standard name.)
2. **Truncation constant?** → Rich-aware truncation to console width. Word-boundary where possible, ends with `…`. The `X/Y` counter (and the obras sub-counter) never truncate; the entity name yields space.
3. **Static line on slow files?** → Yes, optional obras sub-counter `(obras k/N)` inside the line, only when the target has obras in frontmatter. Updates only when the obra number changes, not per API call. Respects requirement 4 while giving real intra-file feedback.
4. **Artifact home?** → OpenSpec change completo: `openspec/changes/add-verify-progress/` (FASE 1: proposal + design + tasks + deltas), consistent with repo workflow.

### Assumptions to confirm at spec approval

- **A1**: Two-phase labels (`Resolviendo` / `Aplicando`) kept as chosen in Q1; the answer-3 example that wrote `Procesando` is read as `Aplicando 45/237: Huerta de Soto (obras 12/30)...`.
- **A2**: Obras sub-counter appears only in the `Aplicando` phase (the only phase that iterates the frontmatter `obras` list).
- **A3**: `--quiet` silences ALL yellow `Aviso:` lines (including the N>1 multi-match filter warning). No-results and final status remain visible.
- **A4**: For a file with obras, the apply line starts at `(obras 0/N)` and the suffix remains at `(obras N/N)` until the file completes.
