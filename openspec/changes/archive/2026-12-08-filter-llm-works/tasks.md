# Tasks: filter-llm-works

## 1. Artefactos (FASE 1)

- [x] 1.1 Crear proposal.md, design.md, tasks.md y el delta MODIFIED de `core-generation`
- [x] 1.2 Validar con `openspec validate filter-llm-works --strict`

## 2. Fase 2 — core (tras aprobación)

- [x] 2.1 `_verificar_autoria(entidad, titulo, documentos)`: comparación por `slugificar`, autoría con `normalizar_autor`/`_coincide_autor`, doc sin `autor` conservado
- [x] 2.2 `combinar_obras`: aplicar `_es_titulo_valido` y `_verificar_autoria` a cada obra del LLM antes de añadirla
- [x] 2.3 `_aplicar_obras_metadatos`: recibir `entidad`/`documentos` y usar `SIN_OBRAS` si el filtrado vacía la lista
- [x] 2.4 `generar_secciones`: parámetro `documentos` reenviado en modo normal y rápido
- [x] 2.5 `cli/main.py`: pasar los documentos parseados a `generar_secciones`

## 3. Fase 2 — tests (tras aprobación)

- [x] 3.1 Test Fix 1: obra del LLM con título genérico no aparece en el perfil
- [x] 3.2 Test Fix 2: obra de otro autor se descarta y la propia se mantiene
- [x] 3.3 Test borde: obra del LLM ausente de metadatos se conserva
- [x] 3.4 Test decisión: documento con el mismo título pero sin `autor` conserva la obra

## 4. Verificación

- [x] 4.1 `pytest tests/core/generation/test_profile.py -v` en verde
- [x] 4.2 `pytest tests/ -q` sin regresiones
- [x] 4.3 `openspec validate filter-llm-works --strict` en verde
