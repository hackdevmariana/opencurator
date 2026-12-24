# add-triage-page-filter

## Why
`oc triage` currently classifies every readable `.pdf/.md/.txt` with the LLM, even
when the file is obviously too short (pamphlet, single chapter, teaser) or too
long for the intended corpus. A deterministic page-count gate before
classification saves tokens and compute, reduces noise, and keeps unwanted files
out of the curation flow while preserving human review.

## What Changes
- cli-layer (ADDED): `oc triage` gains optional `--min-pages INTEGER` and
  `--max-pages INTEGER` flags. When at least one flag is present, triage
  performs a deterministic page-count filter before any LLM call. Known files
  outside the range are reported and, with `--apply`, moved to
  `<directorio>/triage/_rejected/`; unknown page counts pass through with a
  warning. Dry-run remains the default and never writes.
- core-page-filter (ADDED): new capability providing a reusable,
  side-effect-free page-count/filter module (no LLM, no file moves). It reports
  known vs unknown counts and an accept/reject/unknown decision.

## Capabilities

### New Capabilities
- `core-page-filter`: deterministic page-count extraction and range filtering.

### Modified Capabilities
- None.

### Added Capabilities
- `cli-layer`: requirement "the CLI MUST expose page-count filters on triage".
- `core-page-filter`: requirement "the core MUST filter documents by page count".

## Impact
- `core/page_filter.py` (new): deterministic page-count/filter helpers.
- `cli/main.py`: triage flags, pre-LLM filter pass, conditional config loading,
  table/reporting, `_rejected/` moves and JSONL log.
- `tests/core/test_page_filter.py` and
  `tests/cli/test_triage_page_filter.py` (basenames únicos) in FASE 2.
- `docs/commands.md`: regenerated (triage options change).
- No changes to `core/ingestion/converters.py`, `core/query.py`,
  `schemas/`, `core/classification/triage.py`, or data model files.
- No new dependencies; pypdf is already present.
