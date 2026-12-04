## Why

Los módulos de schemas de gobernanza y trazabilidad (relación, revisión/vigencia,
procesamiento/generación) se han desarrollado sin contrato formal. `docs/DATA_MODEL.md`
define sus requisitos, pero no existe una spec verificable bajo metodología Spec-Driven
que sirva de base para validar el código.

## What Changes

- Añadir tres capacidades de especificación que formalizan los contratos Pydantic v2 de:
  - `RelacionMetadata` (relaciones tipadas entre documentos).
  - `RevisionMetadata` y `VigenciaMetadata` (gobierno: revisión y vigencia independientes).
  - `ProcesamientoMetadata` y `GeneracionMetadata` (trazabilidad técnica y de LLM).
- Regenerar `schemas/relacion.py`, `schemas/revision.py` y `schemas/procesamiento.py`
  para cumplir la spec al 100%.

## Capabilities

### New Capabilities
- `relacion-schema`: contrato de `RelacionMetadata` (campos, defaults, enums de estado/origen, `extra="forbid"`).
- `revision-schema`: contrato de `RevisionMetadata` y `VigenciaMetadata` (estados de revisión, `hash_aprobado` SHA-256, vigencia independiente).
- `procesamiento-schema`: contrato de `ProcesamientoMetadata` y `GeneracionMetadata` (herramienta de conversión, trazabilidad LLM opcional).

### Modified Capabilities

## Impact

- Código afectado: `schemas/relacion.py`, `schemas/revision.py`, `schemas/procesamiento.py`.
- Fuera de alcance: `schemas/enums.py`, `schemas/fuente.py`, `schemas/documento.py`.
- Normativa previa: `docs/DATA_MODEL.md`. Sin dependencias nuevas (Pydantic v2).
