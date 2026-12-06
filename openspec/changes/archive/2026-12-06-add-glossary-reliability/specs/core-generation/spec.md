## ADDED Requirements

### Requirement: glossary context MUST be truncated to 2000 characters
Before sending a definition prompt, the context built for a term MUST be
truncated to at most 2000 characters. When truncation happens, the string MUST
end with `... [contexto truncado]` and the total length, marker included, MUST
NOT exceed 2000 characters. The same limit MUST apply to the minimal context
used for retries.

#### Scenario: a 5000-character context is cut to the limit
- **WHEN** a term's built context is 5000 characters long
- **THEN** the context sent to the LLM is at most 2000 characters and ends with
  `... [contexto truncado]`

#### Scenario: a short context is left untouched
- **WHEN** a term's built context is shorter than the limit
- **THEN** it is sent unchanged, without the truncation marker

### Requirement: short definitions MUST be retried with minimal context
The glossary MUST retry a definition exactly once with a minimal context when
the cleaned response is shorter than 20 characters (including an empty one).
The minimal context MUST contain only the documents' titles and summaries,
without body excerpts. If the retried definition is also shorter than 20
characters, the term MUST use the `_(definición no disponible)_` placeholder and
be reported as a failure. No third attempt is made.

#### Scenario: empty first answer is retried with a minimal context
- **WHEN** the LLM returns an empty definition for the full context
- **THEN** a second call is made whose context contains only titles and
  summaries, and its definition is stored when valid

#### Scenario: two short answers fall back to the placeholder
- **WHEN** both the full-context and the minimal-context answers are shorter
  than 20 characters
- **THEN** the term uses the placeholder and counts as a failure
