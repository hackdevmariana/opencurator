## ADDED Requirements

### Requirement: queue removals MUST be index-based and preserve untouched lines
Removing items from `_meta/queue.md` MUST be driven by the 1-based index of the
parsed item list (same order and indexing as `oc queue list`: file order,
comments and blank lines excluded). `remove` MUST delete exactly the target
item line. `clear` MUST delete exactly the lines whose state matches the
selected mode (`all` = every state; `processed` = `procesado` and `ya_existe`;
`errors` = `error`). In every case the header, comments, blank lines, and all
non-target item lines MUST be preserved byte-stable, and removal MUST NOT
delete drafts under `_meta/queue_drafts/` or profiles under `_meta/perfiles/`.

#### Scenario: index matches list order
- **WHEN** a queue file with comments, blanks, and items in mixed states is indexed
- **THEN** index 1 is the first parsed item line and indices follow file order, skipping comments and blanks

#### Scenario: removal preserves header and non-target lines
- **WHEN** one item is removed from a file containing the header, comments, and other items
- **THEN** every other line remains byte-identical and no draft or profile file is modified

#### Scenario: clear filters strictly by state
- **WHEN** `clear` runs with mode `processed`
- **THEN** only lines in states `procesado` and `ya_existe` are removed and lines in all other states are preserved byte-stable
