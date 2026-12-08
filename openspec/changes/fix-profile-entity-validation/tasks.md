# Tasks: fix-profile-entity-validation

## 1. Artefactos

- [x] 1.1 Crear proposal.md, design.md, tasks.md y delta de cli-layer
- [x] 1.2 Validar con `openspec validate fix-profile-entity-validation --strict`

## 2. Implementación

- [x] 2.1 Validar slug de entidad al inicio de `generate_profile`
- [x] 2.2 Añadir tests de entidad inválida y entidad válida

## 3. Verificación

- [x] 3.1 `pytest tests/ -q` en verde
- [x] 3.2 `openspec validate fix-profile-entity-validation --strict` en verde
