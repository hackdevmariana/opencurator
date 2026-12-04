# Design: add-root-document-schema

## Context

`DocumentoMetadata` compone los sub-modelos ya implementados y probados
(`FuenteItem`, `RelacionMetadata`, `RevisionMetadata`, `VigenciaMetadata`,
`ProcesamientoMetadata`, `GeneracionMetadata`). La referencia normativa es
`docs/DATA_MODEL.md` (sección *Root Model: DocumentoMetadata*) y la spec aprobada
`specs/documento-schema/spec.md`.

## Decisions

### D1. `basado_en` como modelo ligero `DependenciaDocumento`
En lugar de `List[Dict[str, str]]` con validación manual, se define un `BaseModel`
ligero `DependenciaDocumento` con `extra="forbid"`, `documento_id` (validador de slug)
y `hash_cuerpo` (validador SHA-256). Ventajas: validación declarativa de Pydantic,
mensajes de error consistentes y rechazo de claves desconocidas en cada entrada.
Se define dentro de `schemas/documento.py` para no crear ficheros adicionales.

### D2. Validación de hashes solo en el nivel propio
`DocumentoMetadata` valida únicamente `hash_cuerpo`. Las rutas anidadas
(`fuentes.*.hash_original`, `revision.hash_aprobado`) no son válidas en
`field_validator` de Pydantic v2; ya se validan dentro de `FuenteItem` y
`RevisionMetadata` respectivamente. `DependenciaDocumento.hash_cuerpo` se valida en
su propio modelo.

### D3. `generar_id` con `strip` final
Se aplica `re.sub(...).strip("-")[:60]` y un `.strip("-")` posterior, para que el
recorte a 60 caracteres nunca deje un guion colgante que invalidaría el slug. La
spec exige que `generar_id` produzca siempre un slug válido.

### D4. Sin `argumento` / `perfil`
`ArgumentoMetadata` y `PerfilMetadata` no existen aún como módulos; se omiten de
`DocumentoMetadata` en este cambio y se añadirán en un cambio futuro.

### D5. Serialización Markdown
`to_frontmatter` usa `model_dump(exclude_none=True, mode="json")` +
`yaml.safe_dump(sort_keys=False, allow_unicode=True, default_flow_style=False)`.
`to_markdown` antepone el frontmatter y un encabezado H1 con el título.
`pyyaml` ya está en `requirements.txt` (`pyyaml>=6.0`), sin cambios.

## Out of Scope

- `argumento.py`, `perfil.py`, CLI, validador de Wiki (cross-document).
- Cambios en `requirements.txt` (pyyaml ya declarado).
