## MODIFIED Requirements

### Requirement: extraer_metadatos MUST prompt the injected LLM and parse semantic JSON
`extraer_metadatos(texto_crudo, tipo_fuente, llm)` MUST validate `tipo_fuente`
against `TipoFuenteItem` before calling the LLM and build a golden-window prompt:
the text sent to the model MUST be `texto_crudo[:15000]`. When the text is longer
than 4000 characters it MUST be presented in two labelled blocks — the first 4000
characters as the document's beginning (source for título and autor) and the
remainder up to 15000 as the continuation (source for resumen and conceptos) —
without duplicating content. Shorter texts MUST be sent as a single block. The
prompt MUST include an explicit instruction to take the real TÍTULO and AUTOR
from the beginning and to ignore final sections such as "En la misma colección",
"Catálogo de la editorial", "Índice" or "Créditos" when determining them. The
response MUST be parsed as JSON yielding exactly the semantic keys `titulo`,
`tags`, `resumen`, `conceptos` with their expected types, plus an optional
`autor` list. A missing `autor` MUST yield `None`; a string `autor` MUST be
coerced to a single-element list; `tags` MUST be normalised to slugs, while
`conceptos` MUST preserve their original form (accents and case included),
dropping only values that cannot produce a slug.

#### Scenario: Fake LLM returning valid JSON produces a typed dict
- **WHEN** the injected LLM returns valid JSON with the semantic keys
- **THEN** a dict with `titulo` (str), `tags` (list), `resumen` (str),
  `conceptos` (list) and `autor` (list or None) is returned

#### Scenario: Missing autor yields None
- **WHEN** the LLM response omits `autor`
- **THEN** the returned dict has `autor` equal to `None`

#### Scenario: String autor is coerced to a list
- **WHEN** the LLM response has `"autor": "Friedrich A. Hayek"`
- **THEN** the returned dict has `autor` equal to `["Friedrich A. Hayek"]`

#### Scenario: The prompt contains tipo_fuente and the text window
- **WHEN** `extraer_metadatos` is called
- **THEN** the recorded prompt includes the `tipo_fuente` value, the beginning of
  the raw text and a request for the `autor` key

#### Scenario: Long text is windowed into labelled blocks
- **WHEN** `texto_crudo` is longer than 15000 characters
- **THEN** the prompt contains a labelled beginning block and a labelled
  continuation block, and does NOT contain any content beyond the first 15000
  characters

#### Scenario: Short text is not duplicated
- **WHEN** `texto_crudo` is 4000 characters or fewer
- **THEN** the prompt contains the text as a single block, not twice

#### Scenario: Anti-distraction instruction is present
- **WHEN** `extraer_metadatos` is called
- **THEN** the prompt instructs the model to take the real title and author from
  the beginning and to ignore final sections such as "En la misma colección"

#### Scenario: A final collection page does not override the cover author
- **WHEN** the beginning of the text names the real author and a final section
  names a different one from the publisher's collection
- **THEN** the extracted `autor` corresponds to the beginning of the text

#### Scenario: Conceptos keep their original form
- **WHEN** the LLM returns `"conceptos": ["Ética Aplicada", "???"]`
- **THEN** the returned `conceptos` equal `["Ética Aplicada"]`, preserving
  accents and case

#### Scenario: Tags are still normalised to slugs
- **WHEN** the LLM returns `"tags": ["Libertad Económica"]`
- **THEN** the returned `tags` equal `["libertad-economica"]`

#### Scenario: Invalid tipo_fuente raises ValueError before calling the LLM
- **WHEN** `tipo_fuente` is not a valid `TipoFuenteItem` value
- **THEN** `ValueError` is raised before the LLM is called
