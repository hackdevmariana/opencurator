## ADDED Requirements

### Requirement: oc verify MUST enrich existing drafts and profiles without an LLM
The CLI MUST expose an `oc verify` command that enriches existing verification targets without calling any LLM provider. Targets are Markdown files under `_meta/queue_drafts/` and `_meta/perfiles/` (processed in stable lexicographic path order, drafts then profiles).

Default behavior MUST be dry-run: report the entities that would be verified, the resolved Q-ids/confidence and the sections that would be written, and write nothing. The `--apply` flag MUST persist the `verificacion` frontmatter and the enrichment sections per the `core-verification` capability. The `--refresh` flag MUST bypass cache for all targets. The `--entity <nombre>` flag MUST restrict processing (and cache invalidation) to the named entity. The `--lang` flag defaults to `es`; any value other than `es` MUST produce a red error and exit 2.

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
