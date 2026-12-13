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

### Requirement: ensamblar_documento MUST compute the fields the LLM must not decide
`ensamblar_documento` MUST derive `id` with `generar_id(titulo)` and
`hash_cuerpo` with `calcular_hash(cuerpo)`; it MUST accept
`(cuerpo, metadatos_propuestos, fuente_original, tipo_documento="fuente",
procesamiento=None, generacion=None)`, validate the optional `procesamiento` and
`generacion` dicts as their schema models, use UTC now for both dates, keep
governance defaults (`borrador` / `vigente`), and pass `resumen` and `autor`
through. When `autor` is proposed and the original source has no author, it MUST
be mirrored into `fuentes[0].autor` without mutating the caller's dict or
overwriting an existing source author.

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

#### Scenario: Proposed autor reaches the document and its source
- **WHEN** `metadatos_propuestos` includes `autor` and the original source has no
  author
- **THEN** the assembled document and `fuentes[0]` both carry that author list

#### Scenario: Existing source author is not overwritten
- **WHEN** the original source already has an `autor` list and metadata proposes a
  different one
- **THEN** `fuentes[0].autor` keeps the original list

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

### Requirement: sugerir_id_desde_nombre MUST derive an id from a semantic filename
The core MUST expose a pure function `sugerir_id_desde_nombre(ruta: Path) ->
str | None` under `core/ingestion/` that returns the normalized id for a file
whose stem follows the `Autor__Titulo.pdf` convention (the stem contains `__`),
or `None` when it does not. The function MUST split the stem on its LAST `__`
separator (the title is the final segment, so multi-word authors are preserved),
normalize each part by lowercasing, stripping accents, removing punctuation and
collapsing spaces and underscores to `-`, and MUST rejoin the parts with `__`,
keeping the separator between author and title (`Autor__Titulo.pdf` becomes
`autor__titulo`). The function MUST return `None` when the stem has no `__` or
when either part normalizes to an empty string, and MUST NOT touch the
filesystem or use any LLM.

#### Scenario: stem with separators yields a normalized id
- **WHEN** `sugerir_id_desde_nombre` receives `Path("Autor__Titulo.pdf")`
- **THEN** it returns `autor__titulo`

#### Scenario: stem without separators returns None
- **WHEN** `sugerir_id_desde_nombre` receives `Path("informe-anual.pdf")`
- **THEN** it returns `None`

#### Scenario: a stem that normalizes to nothing returns None
- **WHEN** `sugerir_id_desde_nombre` receives `Path("__.pdf")`
- **THEN** it returns `None`

#### Scenario: accents and inner separators are normalized per part
- **WHEN** `sugerir_id_desde_nombre` receives
  `Path("Julián__La Acción Humana.pdf")`
- **THEN** it returns `julian__la-accion-humana`

#### Scenario: multi-word authors use underscores inside the author part
- **WHEN** `sugerir_id_desde_nombre` receives
  `Path("Joseph_Alois_Schumpeter__Capitalismo, socialismo y democracia.pdf")`
- **THEN** it returns
  `joseph-alois-schumpeter__capitalismo-socialismo-y-democracia`

#### Scenario: the last separator splits author and title
- **WHEN** `sugerir_id_desde_nombre` receives
  `Path("Joseph__Alois__Schumpeter__Titulo.pdf")`
- **THEN** it returns `joseph-alois-schumpeter__titulo`

#### Scenario: the function does not touch the filesystem
- **WHEN** `sugerir_id_desde_nombre` is called on a path that does not exist
- **THEN** it returns a value derived only from the name, without raising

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

