# Tasks: add-golden-window

## 1. Artefactos

- [x] 1.1 Crear proposal.md, design.md y tasks.md
- [x] 1.2 Crear el delta de `core-ingestion` y validar con `openspec validate add-golden-window --strict`

## 2. Ventana Dorada

- [x] 2.1 Añadir `_LIMITE_PORTADA = 4000` y `_LIMITE_CUERPO = 15000` y construir ambas ventanas en `extraer_metadatos`
- [x] 2.2 Actualizar `_construir_prompt` a dos bloques etiquetados (portada / continuación) sin duplicar en textos cortos
- [x] 2.3 Añadir la instrucción anti-distracción al final absoluto del prompt

## 3. Tests

- [x] 3.1 Test de portada vs "En la misma colección" (Mises gana a Rothbard) y de exclusión del texto más allá de 15000
- [x] 3.2 Test de no duplicación en textos cortos

## 4. Verificación

- [x] 4.1 Ejecutar `.venv/bin/python -m pytest tests/ -q` y dejar la suite en verde
- [x] 4.2 Ejecutar `openspec validate add-golden-window --strict`
- [x] 4.3 Confirmar `openspec status --change add-golden-window` con 4/4 artefactos
