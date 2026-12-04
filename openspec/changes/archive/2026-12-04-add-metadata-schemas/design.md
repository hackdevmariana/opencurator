## Context

The change `add-metadata-schemas` formalizes the Pydantic v2 contracts for the
governance and traceability metadata embedded in every OpenCurator document. The
three modules already exist as drafts created from `docs/DATA_MODEL.md`; this change
turns the approved specifications (`relacion-schema`, `revision-schema`,
`procesamiento-schema`) into the source of truth and aligns the code with them.

## Goals / Non-Goals

**Goals:**
- Make `schemas/relacion.py`, `schemas/revision.py` and `schemas/procesamiento.py`
  satisfy every requirement and scenario of the three approved specs.
- Keep the modules self-contained so they can be validated in isolation before being
  composed in the future root `DocumentoMetadata`.
- Provide pytest coverage mapping one test per spec scenario.

**Non-Goals:**
- Creating `schemas/documento.py` (root model), `argumento.py` or `perfil.py`.
- Modifying `schemas/fuente.py`, `schemas/enums.py` or `schemas/__init__.py`.
- Wiki-level (cross-document) validation.

## Decisions

- **Enums:** `EstadoRevision` and `HerramientaConversion` are imported from
  `schemas.enums` as the single source of truth. Relationship and vigencia states stay
  as inline `Literal`s because `docs/DATA_MODEL.md` defines them inside their classes
  and they are not part of the shared Enums section.
- **`extra="forbid"`:** applied to all five models so unknown fields fail loudly,
  matching validation rule 1.
- **Hash validation:** `hash_aprobado` is validated inside `RevisionMetadata`
  (`^sha256:[a-f0-9]{64}$`) instead of via dotted paths on the root model, because
  Pydantic v2 `field_validator` does not support nested field paths.
- **Defaults:** `RevisionMetadata.estado="borrador"`, `VigenciaMetadata.estado="vigente"`,
  `RelacionMetadata.estado="sugerida"` and `RelacionMetadata.origen="ia"`.
- **Optionality:** every `GeneracionMetadata` field is optional so manually authored
  documents remain valid; `herramienta` and `fecha_conversion` stay required in
  `ProcesamientoMetadata`.

## Risks / Trade-offs

- [Revision and vigencia are independent models] → Independence is only guaranteed by
  keeping the models separate; combined rules (e.g. verified-but-obsolete) will be
  exercised in the root model later. Mitigation: tests build both models together to
  prove they validate without conflict.
- [Regenerating existing drafts] → Risk of accidental behavior change. Mitigation: one
  pytest test per approved scenario acts as a regression gate.
