# Design: add-triage-page-filter

## Context
`oc triage` (`cli/main.py`) is the pre-ingestion epistemological gatekeeper. It
currently scans non-recursive `.pdf/.md/.txt` files, requires `config.yaml`,
extracts text for classification, calls the LLM for every file, and moves files
to `<directorio>/triage/<categoria>/` (or `errores/`) on `--apply`. Dry-run is
the default and no file is moved.

This change adds a deterministic page-count filter that runs before LLM
classification. It MUST save tokens/compute and keep unwanted files out of the
corpus, while preserving backward compatibility when no filter flags are
provided.

## Decisions

1. **Flags**: add `--min-pages INTEGER` and `--max-pages INTEGER` (both
   optional, default `None`). The filter is active only when at least one flag
   is present. With no flags, triage behavior is byte-identical to today: no
   page extraction, no `Páginas` column, no unknown-page warnings, no log.
2. **Validation**: flag values MUST be integers `>= 0`. If both are provided
   and `min_pages > max_pages`, fail with red error and exit 2. Bounds are
   inclusive (`== min` and `== max` pass).
3. **Deterministic, no LLM**: page counting/filtering lives in a new reusable
   core module (`core/page_filter.py`). It MUST NOT call the LLM, MUST NOT move
   files, and MUST NOT depend on `core.ingestion.converters`. PDFs are counted
   deterministically (pypdf already exists); encrypted/corrupt/unreadable PDFs
   yield unknown count. Non-PDF files (`.md`, `.txt`, and any format where page
   count is unavailable) yield unknown count.
4. **Decision model**:
   - known count inside range -> `aceptado` (passes page filter),
   - known count below `min_pages` -> `rechazado_demasiado_corto`,
   - known count above `max_pages` -> `rechazado_demasiado_largo`,
   - unknown count -> `desconocido` (passes filter, warns).
   0 pages is a known count and is filtered normally (rejected only when
   `min_pages > 0`, or when `max_pages < 0` is impossible because values are
   `>=0`).
5. **Pre-LLM gate**: when active, the filter runs for every scanned classifiable
   file before `extraer_texto`/`clasificar_archivo`. Rejected files never reach
   the LLM. Unknown files pass through to the LLM and are warned. Accepted files
   continue to normal classification.
6. **Conditional config**: keep backward compatibility by requiring `config.yaml`
   as today when no flags are active. When flags are active, require
   `config.yaml`/LLM only if at least one file will reach classification
   (accepted-known or unknown). If all files are known-rejected, or there are no
   classifiable files, do not require config and do not call the LLM.
7. **Output (flags active)**: add a `Páginas` column to the triage table:
   `Archivo | Páginas | Categoría propuesta | Destino`. Rejected rows show the
   real page count, category `Rechazado (demasiado corto)` or
   `Rechazado (demasiado largo)`, destination `triage/_rejected/`. Unknown rows
   show `desconocido` and keep normal classification/destination. Print summary
   counts: accepted by pages, rejected too short, rejected too long, unknown
   (passed with warning). Print one line per rejected file with filename and
   actual page count. Print one yellow warning per unknown file.
8. **Dry-run vs apply**: dry-run is default and writes nothing (no moves, no
   dirs, no log). It reports what would be rejected/moved and exits 1 when there
   are pending moves (rejected or category moves). `--apply` moves rejected
   files to `<directorio>/triage/_rejected/` and accepted/unknown files to their
   normal category/error destination after classification. Destination collision
   in `_rejected/` follows current rule: leave source, show yellow
   `⚠️ Destino existe`, do not overwrite.
9. **Log**: append JSONL to `<directorio>/_meta/triage_page_filter.jsonl` only
   on `--apply` and only when a rejected file is actually moved successfully.
   One line per moved rejection: `timestamp` (UTC ISO 8601), `archivo`,
   `paginas`, `motivo`, `min_pages`, `max_pages`, `destino`. No log for
   dry-run, unknown, accepted, collision, or failed move. Create `_meta/` only
   when writing a log line.
10. **Exit codes**: invalid directory/flags/config-when-needed -> exit 2.
    Dry-run with pending moves/rejections -> exit 1. Dry-run with no classifiable
    files -> exit 0. `--apply` with classification errors -> exit 1 (existing).
    `--apply` where only page rejections happened and no classification errors ->
    exit 0. Rejections are expected outcomes, not classification errors.

## Risks / Trade-offs
- Config becomes conditional when flags are active. This is intentional to save
  setup/LLM when the whole batch is rejected, but the spec must state it clearly
  to avoid ambiguity.
- Non-PDF page counts are unknown by design; this avoids heuristics and LLM use,
  at the cost of not filtering `.md/.txt`.
- Zero-page PDFs are treated as known counts, not unknown errors, so `--min-pages`
  behaves predictably.
- The log is local to the triaged directory (`<directorio>/_meta/`) because
  triage does not require an initialized project.
