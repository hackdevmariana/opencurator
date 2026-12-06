# Tasks: add-glossary-quality

## 1. Artefactos

- [x] 1.1 Crear proposal.md, design.md, tasks.md y los deltas de core-ingestion y core-generation
- [x] 1.2 Validar con `openspec validate add-glossary-quality --strict`

## 2. Ingesta (`core/ingestion/metadata.py`)

- [x] 2.1 Guardar `conceptos` en su forma original (strip), descartando solo los que no producen slug; mantener `tags` slugificados
- [x] 2.2 Actualizar `test_tags_and_concepts_are_slugified` al nuevo contrato
- [x] 2.3 Actualizar el ejemplo de `conceptos` en `docs/DATA_MODEL.md`

## 3. Glosario (`core/generation/glossary.py`)

- [x] 3.1 Añadir la instrucción «Responde ÚNICAMENTE en español» a `prompt_definicion`
- [x] 3.2 Añadir `_contiene_cjk` y rechazar definiciones con CJK en `generar_definiciones` (placeholder + fallo)

## 4. Tests

- [x] 4.1 Encabezado con forma legible (`### Acción humana`, no `### accion-humana`)
- [x] 4.2 Definición con caracteres CJK → placeholder y fallo
- [x] 4.3 El prompt de definición contiene la instrucción de idioma

## 5. Verificación

- [x] 5.1 `.venv/bin/python -m pytest tests/ -q` en verde
- [x] 5.2 `openspec validate add-glossary-quality --strict`
- [x] 5.3 Smoke real de `oc generate glossary` en este repo (doc con conceptos crudos)
