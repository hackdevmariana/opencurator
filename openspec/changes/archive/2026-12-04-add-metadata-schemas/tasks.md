## 1. Specification artifacts

- [x] 1.1 Create design.md for add-metadata-schemas
- [x] 1.2 Create tasks.md for add-metadata-schemas

## 2. Implementation

- [x] 2.1 Regenerate schemas/relacion.py (RelacionMetadata)
- [x] 2.2 Regenerate schemas/revision.py (RevisionMetadata, VigenciaMetadata)
- [x] 2.3 Regenerate schemas/procesamiento.py (ProcesamientoMetadata, GeneracionMetadata)

## 3. Tests

- [x] 3.1 Create tests/conftest.py
- [x] 3.2 Create tests/schemas/test_relacion_schema.py
- [x] 3.3 Create tests/schemas/test_revision_schema.py
- [x] 3.4 Create tests/schemas/test_procesamiento_schema.py

## 4. Verification

- [x] 4.1 Run pytest tests/ -v and confirm all scenarios pass
- [x] 4.2 Validate the change with openspec validate add-metadata-schemas --strict
- [x] 4.3 Confirm openspec status reports 4/4 artifacts
