## ADDED Requirements

### Requirement: oc verify MUST enrich existing drafts and profiles without an LLM
The CLI MUST expose an `oc verify` command that enriches existing verification targets without calling any LLM provider. Targets are Markdown files under `_meta/queue_drafts/` and `_meta/perfiles/` (processed in stable lexicographic path order, drafts then profiles).

Default behavior MUST be dry-run: report the entities that would be verified, the resolved Q-ids/confidence and the sections that would be written, and write nothing. The `--apply` flag MUST persist the `verificacion` frontmatter and the enrichment sections per the `core-verification` capability. The `--refresh` flag MUST bypass cache for all targets. The `--entity <nombre>` flag MUST restrict processing (and cache invalidation) to the entities matching the filter per the `core-verification` target-selection rules (shared normalization; `entidad`, `variantes` and slug as sources; bidirectional ordered-subsequence matching with a shorter-side floor of ≥2 tokens). When the filter matches multiple targets, the command MUST process ALL of them (dry-run and `--apply` MUST behave symmetrically) and MUST emit a yellow warning stating the filter, the match count and the matched file names, framing the ambiguity (not repeating the results table). Zero matches MUST produce a yellow message and exit 0. A positional argument passed together with external flags (`--apply`/`--refresh`/`--entity`/`--lang`) MUST be interpreted as `--entity` and MUST use this same matching. The `--lang` flag defaults to `es`; any value other than `es` MUST produce a red error and exit 2.

The command MUST follow AGENTS.md conventions: project not initialized → red error suggesting `oc init`, exit 2; no targets / nothing to do → yellow message, exit 0; per-entity network/verification degradation → yellow warning, exit 0 (no abort); success → green confirmation. It MUST NOT require LLM configuration.

#### Scenario: dry-run reports without writing
- **WHEN** the user runs `oc verify` (no `--apply`) on a project with existing drafts
- **THEN** the command prints the planned verification results (Q-ids/confidence) and no file under `_meta/` is modified, exiting 0

#### Scenario: apply enriches drafts and profiles
- **WHEN** the user runs `oc verify --apply`
- **THEN** each target is enriched with `verificacion` frontmatter and source sections as resolved, the command prints a green summary, and exits 0

#### Scenario: --refresh and --entity limit re-verification
- **WHEN** the user runs `oc verify --apply --refresh --entity "Murray Rothbard"`
- **THEN** only the matching entity is re-verified with cache bypassed and other targets are untouched

#### Scenario: project not initialized fails clearly
- **WHEN** the user runs `oc verify` outside an initialized project
- **THEN** the command prints a red error suggesting `oc init` and exits with code 2

#### Scenario: unsupported language fails clearly
- **WHEN** the user runs `oc verify --lang en`
- **THEN** the command prints a red error indicating only `es` is supported and exits with code 2

#### Scenario: no targets yields a yellow no-op
- **WHEN** the user runs `oc verify --apply` but no drafts or profiles exist
- **THEN** the command prints a yellow "No se ..." message and exits 0

#### Scenario: --entity matches by slug when names differ (observed case)
- **WHEN** the user runs `oc verify --apply --entity "Murray Rothbard"` on a project whose target is `murray-n-rothbard.md` (with `entidad: Murray N. Rothbard` or without a matching `entidad`)
- **THEN** the target is selected by the bidirectional ordered-subsequence rule after shared normalization and is processed

#### Scenario: an ambiguous --entity filter processes all matches with a warning
- **WHEN** the user runs `oc verify --entity "Huerta de Soto"` (or `oc verify --apply --entity "Huerta de Soto"`) and three files match the filter
- **THEN** all three files are processed, a yellow warning states the filter, the match count and the matched file names (in dry-run and in `--apply` alike), and the command exits 0

#### Scenario: a positional argument behaves as --entity
- **WHEN** the user runs `oc verify --apply murray-n-rothbard` (positional together with an external flag)
- **THEN** the positional is treated as an `--entity` filter and selected by the same matching rules
