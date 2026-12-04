# Tasks: add-root-document-schema

## 1. Modelo

- [x] 1.1 Crear `schemas/documento.py` con `DependenciaDocumento` y `DocumentoMetadata`
- [x] 1.2 Implementar validadores: slug de `id`, SHA-256 de `hash_cuerpo`, regla `model_validator` de documentos verificados
- [x] 1.3 Implementar helpers `to_frontmatter`, `to_markdown`, `generar_id`, `calcular_hash`

## 2. Tests

- [x] 2.1 Crear `tests/schemas/test_documento_schema.py` cubriendo los 26 escenarios de la spec
- [x] 2.2 Ejecutar pytest y dejar la suite en verde

## 3. Cierre

- [x] 3.1 Validar el cambio con `openspec validate add-root-document-schema --strict`
- [x] 3.2 Confirmar `openspec status` con 4/4 artefactos completos
