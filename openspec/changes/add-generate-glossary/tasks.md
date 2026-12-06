# Tasks: add-generate-glossary

## 1. Artefactos

- [x] 1.1 Crear proposal.md, design.md y tasks.md
- [x] 1.2 Crear deltas de `core-generation` (ADDED) y `cli-layer` (MODIFIED) y validar con `openspec validate add-generate-glossary --strict`

## 2. Lógica pura (`core/generation/glossary.py`)

- [x] 2.1 Estructura de datos (entrada/referencia) y agrupación por clave slug con conteo de formas
- [x] 2.2 Selección de forma más frecuente (desempate: mayúscula inicial) y variantes
- [x] 2.3 Construcción de contexto (título, resumen, hasta 2 frases por doc, match por slug)
- [x] 2.4 Generación de definiciones por término con el LLM inyectado y placeholder ante fallo
- [x] 2.5 Renderizado Markdown: timestamp UTC, orden alfabético, marcador de 1 documento, enlaces relativos

## 3. CLI (`cli/main.py`)

- [x] 3.1 Implementar `generate glossary`: cargar docs, omitir inválidos con aviso, llamar `core/`, progreso Rich
- [x] 3.2 Escribir `_meta/glosario.md`, mostrar resumen y códigos de salida (0/1/2)

## 4. Tests

- [x] 4.1 3 docs mockeados → 5 términos únicos, deduplicación y orden alfabético
- [x] 4.2 Forma más frecuente, desempate por mayúscula inicial y línea de variantes
- [x] 4.3 Enlaces relativos y marcador `*(concepto en un solo documento)*`
- [x] 4.4 Fallo del LLM en un término → archivo generado + placeholder
- [x] 4.5 CLI: genera el archivo y muestra resumen (exit 0); fallos parciales → exit 1

## 5. Verificación

- [x] 5.1 Ejecutar `.venv/bin/python -m pytest tests/ -q` y dejar la suite en verde
- [x] 5.2 Ejecutar `openspec validate add-generate-glossary --strict`
- [x] 5.3 Smoke manual con proyecto real y `oc generate glossary`
