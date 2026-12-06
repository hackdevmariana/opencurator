# Tasks: add-generate-profile

## 1. Artefactos

- [x] 1.1 Crear proposal.md, design.md y tasks.md
- [x] 1.2 Crear deltas de `core-generation` (ADDED) y `cli-layer` (MODIFIED) y validar con `openspec validate add-generate-profile --strict`

## 2. Lógica pura (`core/generation/profile.py`)

- [x] 2.1 Implementar `buscar_menciones` (metadatos + cuerpo, normalización NFD, frontera de palabra)
- [x] 2.2 Construir contexto por documento (título, resumen, fragmentos)
- [x] 2.3 Generar las tres secciones con el LLM inyectado (placeholder y aviso ante fallo)
- [x] 2.4 Renderizar Markdown: cabecera, timestamp, secciones y referencias relativas ordenadas

## 3. CLI (`cli/main.py`)

- [x] 3.1 Reemplazar el stub `generate_profile`: parseo tolerante, búsqueda de menciones
- [x] 3.2 Entidad ausente → error claro + exit 2; escritura del artefacto y resumen; fallo parcial → exit 1

## 4. Tests

- [x] 4.1 Búsqueda: agrupación por documento, conteo, acentos/case y frontera ("Luis" ≠ "Luisa")
- [x] 4.2 Render: cuatro secciones, enlaces relativos desde `_meta/perfiles/`, orden por menciones
- [x] 4.3 Fallo de una sección → placeholder y sin abortar
- [x] 4.4 CLI: artefacto + resumen (exit 0), entidad ausente (exit 2), fallo parcial (exit 1)

## 5. Verificación

- [x] 5.1 Ejecutar `.venv/bin/python -m pytest tests/ -q` y dejar la suite en verde
- [x] 5.2 Ejecutar `openspec validate add-generate-profile --strict`
- [x] 5.3 Smoke manual con proyecto real y `oc generate profile`
