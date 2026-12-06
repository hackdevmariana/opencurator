## ADDED Requirements

### Requirement: glossary definition prompts MUST request Spanish-only answers
The prompt used to request a term definition MUST instruct the model to answer
only in Spanish, explicitly forbidding the use of other languages.

#### Scenario: the definition prompt contains the language instruction
- **WHEN** a definition prompt is built for a term
- **THEN** it contains the instruction to respond only in Spanish and not to use
  other languages

### Requirement: definitions containing CJK characters MUST be rejected
A definition containing CJK characters MUST be rejected after cleaning: if it
holds Han ideographs, hiragana/katakana or hangul, the term MUST use the
`_(definición no disponible)_` placeholder and the failure MUST be reported,
without an additional language-specific retry.

#### Scenario: a Chinese definition falls back to the placeholder
- **WHEN** the LLM returns a definition containing Chinese characters such as
  "市场竞争对于企业"
- **THEN** the term uses the placeholder definition and counts as a failure

#### Scenario: a Spanish definition is accepted
- **WHEN** the LLM returns a Spanish definition without CJK characters
- **THEN** the definition is stored for the term
