# core-generation Specification

## Purpose
TBD - created by archiving change add-generate-glossary. Update Purpose after archive.
## Requirements
### Requirement: glossary generation MUST group concepts and build context
`generar_glosario` MUST read every `.md` file in `00_inbox/` and `10_docs/` and
group their `conceptos` by slug key (case- and accent-insensitive: "Socialismo"
and "socialismo" are the same term). The displayed term MUST be the most
frequent raw form across all documents; ties MUST be broken in favour of a form
starting with a capital letter. When several distinct forms exist, the entry
MUST show a `*(también aparece como: …)*` line listing the other forms. For
each term the context MUST include the titles, summaries and up to 2 excerpt
sentences of every document where the term appears (matched by slugified
sentence). Terms appearing in a single document MUST still be included.

#### Scenario: three mocked documents yield five unique terms
- **WHEN** three documents declare overlapping concept lists
- **THEN** the glossary contains exactly the unique terms in alphabetical order
  of their slug key

#### Scenario: case and accent variants collapse into one term
- **WHEN** three documents declare "Socialismo", "socialismo" and "socialismo"
- **THEN** a single term is displayed as `socialismo` with references to all
  three documents

#### Scenario: the displayed form prefers the most common variant
- **WHEN** "cálculo económico" appears twice and "Cálculo económico" once across
  documents
- **THEN** the heading is `### cálculo económico`

#### Scenario: a capitalised form wins ties
- **WHEN** "Socialismo" and "socialismo" appear the same number of times
- **THEN** the heading is `### Socialismo`

#### Scenario: variants are listed under the heading
- **WHEN** a term has more than one distinct declared form
- **THEN** a `*(también aparece como: …)*` line follows the heading listing the
  other forms

#### Scenario: a single-document concept is included
- **WHEN** a concept appears in only one document
- **THEN** the term is included in the glossary

### Requirement: each term MUST get an LLM definition
For each unique term the system MUST ask the injected LLM for a short definition
(2-3 sentences) based on the term's context, processing terms in alphabetical
order. A failure generating one term's definition MUST NOT abort the glossary:
the entry MUST be rendered with the placeholder `_(definición no disponible)_`
and the failure MUST be reported.

#### Scenario: a failing definition does not abort the glossary
- **WHEN** the LLM raises for one term but succeeds for the rest
- **THEN** the glossary is still produced, the failed term carries the
  placeholder definition, and the failure is reported

### Requirement: the glossary Markdown MUST use the agreed format
The glossary MUST be written to `_meta/glosario.md` with this structure:
`# Glosario`, a `Generado automáticamente el <ISO-8601 UTC>` line, `## Términos`,
then one `### <term>` section per term in alphabetical order containing the
definition, the marker `*(concepto en un solo documento)*` when the term appears
in exactly one document (and no marker otherwise), and a `**Referencias:**` list
of relative links from `_meta/` to each source document using the document title
as link text.

#### Scenario: relative links point at the source documents
- **WHEN** a term appears in a document under `00_inbox/` and another under
  `10_docs/`
- **THEN** its references are `../00_inbox/<file>.md` and
  `../10_docs/<file>.md`

#### Scenario: a single-document term carries the marker
- **WHEN** a term appears in exactly one document
- **THEN** the entry includes the line `*(concepto en un solo documento)*`

#### Scenario: a multi-document term carries no marker
- **WHEN** a term appears in two or more documents
- **THEN** the entry does not include the single-document marker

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

