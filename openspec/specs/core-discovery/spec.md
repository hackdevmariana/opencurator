# core-discovery Specification

## Purpose
TBD - created by archiving change 2026-12-15-add-discover-command. Update Purpose after archive.
## Requirements
### Requirement: the core MUST discover entities from Markdown documents
`core/discovery.py` MUST be the single implementation of entity discovery:
the CLI MUST NOT embed the prompt, the JSON parsing or the merge logic.
`prompt_descubrimiento(texto)` MUST instruct the model to IGNORE incidental
proper nouns (for example a name appearing only in "Juan comentó…") and to
focus on Autores/Pensadores, Obras and Conceptos Técnicos, and MUST demand a
single strict JSON object of the shape `{"autores": [...], "obras": [...],
"conceptos": [...]}` listing exactly those three keys and forbidding any
prose; `texto` MUST be truncated to `MAX_CHARS_DESCUBRIMIENTO = 6000`
characters before prompting.
`descubrir_entidades(texto, llm)` MUST send that prompt to the injected
provider, strip code fences, parse the JSON and return a frozen
`EntidadesDescubiertas` dataclass whose `autores`, `obras` and `conceptos`
are tuples of non-empty strings; unusable JSON, missing keys or non-list
values MUST raise `ValueError` and MUST never silently yield empty lists.
`fusionar_entidades(existentes, nuevas)` MUST return the union of both
iterables deduplicated case-insensitively and sorted casefold-ascending, so
that merging is idempotent.
`inyectar_entidades(ruta, detectadas)` MUST rewrite only the YAML
frontmatter of `ruta`, adding the merged `entidades:` list while preserving
the Markdown body byte for byte without touching `fecha_modificacion` or
`hash_cuerpo`, MUST return `False` and leave the file untouched when the
merge adds nothing, MUST raise `ValueError` when the file has no valid
frontmatter, and MUST be the only write path for entity injection.

#### Scenario: the prompt filters noise and demands the three lists
- **WHEN** `prompt_descubrimiento` is called with sample text
- **THEN** it contains the JSON shape with `autores`, `obras` and
  `conceptos`, an instruction to ignore incidental names such as one appearing
  only in "Juan comentó…", and the focus on Autores/Pensadores, Obras and
  Conceptos Técnicos

#### Scenario: a valid answer yields the entities
- **WHEN** `descubrir_entidades` receives `{"autores": ["Ada Lovelace"],
  "obras": [], "conceptos": ["máquina analítica"]}`
- **THEN** it returns an `EntidadesDescubiertas` with those values as tuples

#### Scenario: an unusable answer raises
- **WHEN** `descubrir_entidades` receives prose, a missing key or a
  non-list value
- **THEN** `ValueError` is raised and no empty result is returned

#### Scenario: merging is idempotent and ordered
- **WHEN** `fusionar_entidades(["ada", "Ada"], ["BOB"])` is called and its
  result is merged again with `["Ada", "BOB"]`
- **THEN** both calls return `["Ada", "BOB"]`

#### Scenario: injection preserves the body byte for byte
- **WHEN** `inyectar_entidades` runs on a document with body
  `Cuerpo exacto.\n`
- **THEN** the body bytes are identical afterwards, only `entidades:` was
  added to the frontmatter, and the function returns `True`

#### Scenario: injection without new entities does not rewrite
- **WHEN** `inyectar_entidades` runs with entities already present in the
  file
- **THEN** the file bytes are unchanged and the function returns `False`

