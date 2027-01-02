## ADDED Requirements

### Requirement: queue type changes MUST be index-based and preserve untouched lines
Changing the type of an existing item in `_meta/queue.md` MUST be driven by the
1-based index of the parsed item list (same order and indexing as `oc queue
list`: file order, comments and blank lines excluded), MUST be a no-op when the
requested type equals the current type, and MUST accept only the types `autor`,
`obra` and `concepto`.

The mutation MUST rewrite only the target item line: the `[<tipo>]` token MUST be
replaced by the new type while the rest of that line (entity, metadata keys,
values, order, spacing and line ending) is preserved byte-stable. All other lines
(header, comments, blank lines and non-target items) MUST be preserved
byte-stable. The resulting line MUST still parse under the canonical grammar.

Because the `autor` metadata is only valid on `obra` items, changing an `obra`
item to a non-`obra` type (`autor` or `concepto`) MUST remove the `autor`
metadata from that line; any remaining metadata MUST keep its relative order and
text.

A type change MUST NOT create a second active line: if another item already in
state `pendiente` or `necesita_clarificación` holds the resulting type with the
same normalized entity key, the operation MUST NOT write the file and MUST
report the existing line in its canonical serialization (same rendering as
`add`), following the same duplicate rule as `add`.

A malformed queue line MUST abort the operation before index resolution and
before any write: reading/parsing validates grammar line by line (same parser as
`leer_items`/`list`/`remove`), so a line that does not match the canonical
grammar raises the parser's identifying error and no mutation occurs.

A type change MUST NOT modify or delete anything under `_meta/queue_drafts/` or
`_meta/perfiles/`, MUST NOT alter the `borrador`/`procesado` metadata of a
processed item, and MUST NOT require `config.yaml` or an LLM.

#### Scenario: type change rewrites only the type token
- **WHEN** the queue contains `- [ ] [autor] Charles Murray — contexto: anarcocapitalismo` and index 1 is changed to `concepto`
- **THEN** the line becomes `- [ ] [concepto] Charles Murray — contexto: anarcocapitalismo` with the metadata byte-identical and every other line unchanged

#### Scenario: same type is a no-op that does not write
- **WHEN** the requested type equals the item's current type
- **THEN** the file is not written and the operation reports the no-op

#### Scenario: obra to autor removes the autor metadata
- **WHEN** an item `- [x] [obra] La ética de la libertad — autor: Murray Rothbard · estado: ya_existe · procesado: 2026-01-01` is changed to `autor`
- **THEN** the `autor` metadata is removed, the remaining metadata keeps its order and text, the line parses again, and `estado`/`procesado` are unchanged

#### Scenario: a duplicate active item is not written
- **WHEN** the type change would make the item match an existing `pendiente` item with the same type and normalized entity
- **THEN** the file is unchanged and the existing line is reported

#### Scenario: a processed item keeps its draft metadata
- **WHEN** an item in state `procesado` (carrying `borrador` metadata) is retyped
- **THEN** only the type token changes, the `borrador`/`procesado` metadata is preserved, and no draft or profile file is modified

#### Scenario: an out-of-range index fails without writing
- **WHEN** the requested index is 0, negative, or greater than the item count (including an empty or missing queue file)
- **THEN** a `ValueError` with the message `Índice <n> fuera de rango (la cola tiene <m> ítem(s)).` is raised and the file is unchanged

#### Scenario: a malformed queue file is rejected
- **WHEN** reading `_meta/queue.md` hits a line that does not match the canonical grammar
- **THEN** a `ValueError` identifying the malformed line (the parser's grammar error, e.g. `Línea <n> de '_meta/queue.md' no cumple la gramática: ...`) is raised before index resolution and the file is unchanged
