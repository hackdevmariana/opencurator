# core-ingestion Specification

## Purpose
TBD - created by archiving change add-ingestion-core. Update Purpose after archive.
## Requirements
### Requirement: LLM access MUST go through an injected LLMProvider protocol
The core MUST obtain LLM completions only via an object exposing
`generar(prompt: str) -> str`; no concrete provider may be imported by the core.

#### Scenario: A fake provider satisfies the protocol
- **WHEN** an object with a `generar(prompt: str) -> str` method is passed to `extraer_metadatos`
- **THEN** the function calls it exactly once and uses its returned string

### Requirement: convertir_pdf MUST return a (markdown, raw) tuple without side effects
The function MUST read the PDF at `ruta` with MarkItDown and return
`(cuerpo_markdown, texto_crudo)` as non-empty strings, without writing files.

#### Scenario: Valid local PDF converts to non-empty strings
- **WHEN** `convertir_pdf` receives the path of a valid PDF fixture
- **THEN** it returns a tuple of two non-empty strings containing the document text

#### Scenario: Missing file raises FileNotFoundError
- **WHEN** `convertir_pdf` receives a nonexistent path
- **THEN** `FileNotFoundError` is raised

#### Scenario: Conversion does not write files
- **WHEN** `convertir_pdf` completes successfully
- **THEN** no new files exist in the working directory

### Requirement: convertir_url MUST return a (markdown, raw) tuple without side effects
The function MUST extract the URL content with trafilatura and return
`(cuerpo_markdown, texto_crudo)` as non-empty strings, without writing files.

#### Scenario: Successful extraction returns non-empty strings
- **WHEN** the underlying extractor returns content for the URL
- **THEN** both returned strings are non-empty

#### Scenario: Extraction failure surfaces as an exception
- **WHEN** the underlying extractor raises an error
- **THEN** the exception propagates instead of returning empty strings

#### Scenario: Empty extraction is rejected
- **WHEN** extraction completes but yields no text
- **THEN** `ValueError` is raised

### Requirement: extraer_metadatos MUST prompt the injected LLM and parse semantic JSON
`extraer_metadatos(texto_crudo, tipo_fuente, llm)` MUST validate `tipo_fuente`
against `TipoFuenteItem` before calling the LLM, build a prompt containing both
inputs, and parse the response as JSON yielding exactly the semantic keys
`titulo`, `tags`, `resumen`, `conceptos` with their expected types.

#### Scenario: Fake LLM returning valid JSON produces a typed dict
- **WHEN** the injected LLM returns valid JSON with the semantic keys
- **THEN** a dict with `titulo` (str), `tags` (list), `resumen` (str) and `conceptos` (list) is returned

#### Scenario: The prompt contains tipo_fuente and texto_crudo
- **WHEN** `extraer_metadatos` is called
- **THEN** the recorded prompt includes both the `tipo_fuente` value and the raw text

#### Scenario: Invalid JSON raises ValueError
- **WHEN** the LLM response is not parseable as JSON
- **THEN** `ValueError` is raised

#### Scenario: Missing or wrongly typed semantic keys raise ValueError
- **WHEN** the parsed JSON lacks a required key or a key has the wrong type
- **THEN** `ValueError` is raised

#### Scenario: Extra keys in the LLM JSON are ignored
- **WHEN** the JSON also contains keys like `id` or `hash_cuerpo`
- **THEN** only the four semantic keys are returned

#### Scenario: Invalid tipo_fuente raises ValueError before calling the LLM
- **WHEN** `tipo_fuente` is not a valid `TipoFuenteItem` value
- **THEN** `ValueError` is raised and the injected LLM is never called

### Requirement: ensamblar_documento MUST compute the fields the LLM must not decide
`ensamblar_documento` MUST derive `id` with `generar_id(titulo)` and
`hash_cuerpo` with `calcular_hash(cuerpo)`; it MUST accept
`(cuerpo, metadatos_propuestos, fuente_original, tipo_documento="fuente",
procesamiento=None, generacion=None)`, validate the optional `procesamiento` and
`generacion` dicts as their schema models, use UTC now for both dates, keep
governance defaults (`borrador` / `vigente`) and pass `resumen` through.

#### Scenario: id is derived from the proposed titulo
- **WHEN** `metadatos_propuestos["titulo"]` is `"La Escuela de Salamanca"`
- **THEN** `id` equals `generar_id` of that titulo

#### Scenario: hash_cuerpo equals calcular_hash of the body
- **WHEN** `ensamblar_documento` receives a `cuerpo`
- **THEN** `hash_cuerpo` equals `DocumentoMetadata.calcular_hash(cuerpo)`

#### Scenario: Governance starts as borrador and vigente
- **WHEN** a document is assembled
- **THEN** `revision.estado` is `"borrador"` and `vigencia.estado` is `"vigente"`

#### Scenario: Dates are timezone-aware UTC datetimes
- **WHEN** a document is assembled
- **THEN** both dates are aware datetimes close to the current UTC time

#### Scenario: LLM-proposed computed fields are ignored
- **WHEN** `metadatos_propuestos` also contains `id` or `hash_cuerpo` values
- **THEN** those values are ignored and the code-computed ones are used

#### Scenario: Missing titulo raises
- **WHEN** `metadatos_propuestos` has no `titulo`
- **THEN** validation fails with a "Field required" error

#### Scenario: procesamiento and generacion dicts are validated and preserved
- **WHEN** valid `procesamiento` and `generacion` dicts are passed
- **THEN** the assembled document preserves them as typed models

#### Scenario: invalid procesamiento dict is rejected
- **WHEN** `procesamiento` lacks `herramienta` or has an invalid tool name
- **THEN** `ValidationError` is raised

### Requirement: ensamblar_documento MUST validate fuente_original as FuenteItem
`fuente_original` MUST be accepted as a plain dict and validated into a
`FuenteItem`, so type-specific source rules apply.

#### Scenario: Valid source dict becomes a FuenteItem
- **WHEN** `fuente_original` is a valid `pdf` source dict
- **THEN** `fuentes` contains one validated `FuenteItem`

#### Scenario: Invalid source dict is rejected
- **WHEN** `fuente_original` is a `pdf` dict without `archivo_original`
- **THEN** `ValidationError` is raised

### Requirement: guardar_crudo MUST persist raw text as Markdown with its SHA-256
`guardar_crudo(texto_crudo, directorio)` MUST write the text to
`directorio/<sha256-hex>.md` (creating the directory if needed) and return
`"sha256:<hex>"` computed with `DocumentoMetadata.calcular_hash`.

#### Scenario: Writes a Markdown file and returns the matching hash
- **WHEN** `guardar_crudo` is called with text and a directory under `tmp_path`
- **THEN** a `.md` file named with the hash hex exists, its content equals the text,
  and the returned string equals `DocumentoMetadata.calcular_hash(texto_crudo)`

#### Scenario: Missing directory is created
- **WHEN** `directorio` does not exist
- **THEN** it is created and the file is written inside it

#### Scenario: Same content is idempotent
- **WHEN** `guardar_crudo` is called twice with the same text
- **THEN** the same path is used and the returned hashes are equal

#### Scenario: Invalid hash format is never returned
- **WHEN** `guardar_crudo` returns successfully
- **THEN** the result matches `^sha256:[a-f0-9]{64}$`

