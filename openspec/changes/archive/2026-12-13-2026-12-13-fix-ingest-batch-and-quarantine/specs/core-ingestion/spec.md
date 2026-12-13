# Spec delta: core-ingestion

## ADDED Requirements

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
