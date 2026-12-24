# core-page-filter Specification

## Purpose
TBD - created by archiving change 2026-12-22-add-triage-page-filter. Update Purpose after archive.
## Requirements
### Requirement: the core MUST filter documents by page count
`core/page_filter.py` MUST be the single reusable implementation of
deterministic page-count filtering for triage and other commands. It MUST NOT
invoke any LLM, MUST NOT move or rewrite files, and MUST NOT depend on
`core.ingestion.converters`. The module MUST expose a pure decision API that,
given a file path and optional `min_pages`/`max_pages` bounds, returns a
structured result containing the file name/path context needed by callers, the
known page count or `None`, a decision, and a reason. The decision MUST be one
of: `aceptado`, `rechazado_demasiado_corto`, `rechazado_demasiado_largo`, or
`desconocido`.

When neither bound is provided, the module MUST report that filtering is not
active and MUST NOT inspect the file. When at least one bound is provided, it
MUST determine the page count deterministically. For a readable PDF it MUST
return the known page count (including `0`). For an encrypted, corrupt, or
otherwise unreadable PDF, and for any non-PDF file whose page count cannot be
determined, it MUST return `desconocido` with no page count and MUST NOT raise
as a normal control-flow outcome.

Validation MUST be deterministic: bounds, when present, MUST be integers `>= 0`;
if both bounds are present and `min_pages > max_pages` the module MUST raise
`ValueError`. A known count passes when it is within the inclusive range
(`[min_pages, max_pages]`, treating a missing bound as unbounded). A known count
below `min_pages` is `rechazado_demasiado_corto`; a known count above
`max_pages` is `rechazado_demasiado_largo`.

#### Scenario: no bounds means the filter is inactive
- **WHEN** the filter is called with `min_pages=None` and `max_pages=None`
- **THEN** it returns an inactive/accepted result without reading the file and without calling any LLM

#### Scenario: a PDF inside the inclusive range is accepted
- **WHEN** a readable 15-page PDF is evaluated with `min_pages=10` and `max_pages=20`
- **THEN** the result is `aceptado` with page count `15`

#### Scenario: a short PDF is rejected before any LLM step
- **WHEN** a readable 3-page PDF is evaluated with `min_pages=10`
- **THEN** the result is `rechazado_demasiado_corto` with page count `3`

#### Scenario: a long PDF is rejected
- **WHEN** a readable 250-page PDF is evaluated with `max_pages=200`
- **THEN** the result is `rechazado_demasiado_largo` with page count `250`

#### Scenario: a zero-page PDF is a known count
- **WHEN** a readable 0-page PDF is evaluated with `min_pages=1`
- **THEN** the result is `rechazado_demasiado_corto` with page count `0`

#### Scenario: an encrypted or corrupt PDF is unknown
- **WHEN** a PDF cannot be read to determine its page count
- **THEN** the result is `desconocido` with no page count and no exception is raised

#### Scenario: a non-PDF file is unknown
- **WHEN** a `.md` or `.txt` file is evaluated with an active page filter
- **THEN** the result is `desconocido` with no page count

#### Scenario: invalid bounds are rejected
- **WHEN** the filter is called with `min_pages=20` and `max_pages=10`, or with a negative bound
- **THEN** it raises `ValueError`

