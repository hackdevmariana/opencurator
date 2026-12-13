# Spec delta: core-ingestion

## ADDED Requirements

### Requirement: detectar_duplicados MUST group PDFs by content similarity
`core.ingestion.dedup` MUST expose `detectar_duplicados(directorio, umbral)`,
which returns the groups of duplicate PDFs found under `directorio` without
writing or deleting anything. It MUST expand `*.pdf` in deterministic order,
compute each file's SHA-256 and group byte-identical files at 100% similarity
without extracting their text. For files with distinct hashes it MUST extract
the text with `convertir_pdf`; a file whose extraction fails MUST be skipped
without aborting the whole detection and MUST be reported to the caller. It
MUST compare every remaining pair with
`difflib.SequenceMatcher(None, a, b, autojunk=False).ratio()` and group the
pairs whose similarity is at or above `umbral` into deterministic connected
components. It MUST also expose the pure function `elegir_conservado(grupo)`,
which returns the path whose stem contains `__` when exactly one does and the
alphabetically first path otherwise.

#### Scenario: identical files are grouped by hash
- **WHEN** two files are byte-for-byte identical
- **THEN** they are returned in one group with 100% similarity and their text is
  not extracted

#### Scenario: similarity above the threshold is grouped
- **WHEN** two distinct files have a text similarity of 92% and the threshold is
  85
- **THEN** they are returned in one group

#### Scenario: similarity below the threshold is discarded
- **WHEN** two distinct files have a text similarity of 70% and the threshold is
  85
- **THEN** they are not returned as a group

#### Scenario: chained similarities form one group
- **WHEN** three files are similar enough that A matches B and B matches C
- **THEN** all three are returned in one group

#### Scenario: an unreadable file does not abort detection
- **WHEN** one file cannot be extracted and another pair is similar
- **THEN** the unreadable file is skipped and the similar pair is still
  returned

#### Scenario: the kept file follows the semantic convention
- **WHEN** `elegir_conservado` receives a group where exactly one stem contains
  `__`
- **THEN** that path is returned

#### Scenario: the kept file falls back to alphabetical order
- **WHEN** `elegir_conservado` receives a group where none or every stem
  contains `__`
- **THEN** the alphabetically first path is returned deterministically
