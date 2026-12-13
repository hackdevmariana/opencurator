# Spec delta: core-ingestion

## ADDED Requirements

### Requirement: sugerir_id_desde_nombre MUST derive an id from a semantic filename
The core MUST expose a pure function `sugerir_id_desde_nombre(ruta: Path) ->
str | None` under `core/ingestion/` that returns the normalized id for a file
whose stem follows the `Autor__Titulo.pdf` convention (the stem contains `__`),
or `None` when it does not. Normalization MUST lowercase the stem, strip accents
and collapse separators to `-`, the same convention as
`DocumentoMetadata.generar_id` (so `Autor__Titulo.pdf` becomes `autor-titulo`).
The function MUST return `None` when the normalized id is empty and MUST NOT
touch the filesystem or use any LLM.

#### Scenario: stem with separators yields a normalized id
- **WHEN** `sugerir_id_desde_nombre` receives `Path("Autor__Titulo.pdf")`
- **THEN** it returns `autor-titulo`

#### Scenario: stem without separators returns None
- **WHEN** `sugerir_id_desde_nombre` receives `Path("informe-anual.pdf")`
- **THEN** it returns `None`

#### Scenario: a stem that normalizes to nothing returns None
- **WHEN** `sugerir_id_desde_nombre` receives `Path("__.pdf")`
- **THEN** it returns `None`

#### Scenario: the function does not touch the filesystem
- **WHEN** `sugerir_id_desde_nombre` is called on a path that does not exist
- **THEN** it returns a value derived only from the name, without raising
