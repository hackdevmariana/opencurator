# core-classification Specification

## Purpose
TBD - created by archiving change 2026-12-14-add-triage-command. Update Purpose after archive.
## Requirements
### Requirement: the core MUST classify triage files with an LLM prompt
`core/classification/triage.py` MUST be the single implementation of triage classification: it MUST define `CATEGORIAS = ("Libro", "Articulo", "Ensayo", "Capitulo", "Resumen", "Resena", "Anuncio", "Legislacion", "Otro")` as the single source of truth for allowed categories plus `CATEGORIA_ERROR = "Desconocido"` for failures, and the CLI MUST NOT embed the prompt, the category list or the JSON parsing. `extraer_texto(ruta)` MUST read the first `PAGINAS_TRIAGE = 5` pages of a PDF with `pypdf` without touching `core.ingestion.converters`, MUST read `.md` and `.txt` files directly, MUST truncate every result to `MAX_CHARS = 6000` characters, and MUST raise `ValueError` for unreadable or textless files. `prompt_clasificacion(texto)` MUST include a short definition with an example for every category — explicitly distinguishing `Libro` from `Resumen`, `Resena`, `Anuncio` and `Legislacion` (promotional material with ISBN/price and no argumentative content is `Anuncio`, a synthesis of a major work is `Resumen`, a critique of an existing work is `Resena`, an official/legal document such as a Real Decreto or BOE norm is `Legislacion`) — and MUST demand a single strict JSON object of the shape `{"categoria": "<categoría>", "confianza": "alta|media|baja"}` listing exactly the allowed categories and forbidding any prose. `clasificar_archivo(texto, llm)` MUST send that prompt to the injected provider, strip code fences, parse the JSON, and return a frozen `Clasificacion` dataclass with `categoria` and `confianza` only when `categoria` is one of `CATEGORIAS` and `confianza` is one of `alta`, `media` or `baja`; any other outcome — unusable JSON, missing keys, category outside the set, invalid confidence — MUST raise `ValueError` and MUST never silently fall back to a default category.

#### Scenario: the prompt demands strict JSON with definitions for the allowed categories
- **WHEN** `prompt_clasificacion` is called with sample text
- **THEN** the prompt contains the JSON shape `{"categoria": ..., "confianza": ...}`, each of `Libro`, `Articulo`, `Ensayo`, `Capitulo`, `Resumen`, `Resena`, `Anuncio`, `Legislacion` and `Otro`, and the examples distinguishing `Libro`, `Resumen`, `Resena` and `Anuncio`

#### Scenario: a valid answer yields the classification
- **WHEN** `clasificar_archivo` receives `{"categoria": "Ensayo", "confianza": "alta"}` (optionally inside code fences)
- **THEN** it returns a `Clasificacion` with `categoria="Ensayo"` and `confianza="alta"`

#### Scenario: an unusable answer raises
- **WHEN** `clasificar_archivo` receives prose or a category outside the set or an invalid `confianza`
- **THEN** `ValueError` is raised and no default category is returned

#### Scenario: pdf extraction reads only the first pages
- **WHEN** `extraer_texto` is called on `tests/fixtures/minimal.pdf`
- **THEN** non-empty text is returned after reading at most `PAGINAS_TRIAGE` pages

#### Scenario: long text files are truncated
- **WHEN** `extraer_texto` is called on a `.txt` longer than `MAX_CHARS`
- **THEN** the result has at most `MAX_CHARS` characters

#### Scenario: unreadable files raise
- **WHEN** `extraer_texto` is called on a missing or textless file
- **THEN** `ValueError` is raised

