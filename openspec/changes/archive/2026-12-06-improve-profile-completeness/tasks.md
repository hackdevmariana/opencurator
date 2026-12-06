# Tasks: improve-profile-completeness

## 1. Artefactos

- [x] 1.1 Crear proposal.md, design.md, tasks.md y el delta de core-generation
- [x] 1.2 Validar con `openspec validate improve-profile-completeness --strict`

## 2. Prompts y contexto (`core/generation/profile.py`)

- [x] 2.1 Reescribir los prompts de resumen, ideas, obras y `--quick` con instrucciones de exhaustividad, conservando anclajes y «solo español»
- [x] 2.2 Subir el contexto del perfil a 3000 caracteres con `LIMITE_CONTEXTO_PERFIL`

## 3. Obras deterministas (`core/generation/profile.py`)

- [x] 3.1 Implementar `extraer_obras_de_metadatos` (autor del documento y autor de fuentes)
- [x] 3.2 Implementar `combinar_obras` sin duplicados y con origen (`metadatos`/`ia`)
- [x] 3.3 Pasar a `Obra` con origen en `generar_secciones` (normal y `--quick`) y en el frontmatter
- [x] 3.4 Añadir `TITULOS_GENERICOS` y `_es_titulo_valido`, y aplicarlo en `extraer_obras_de_metadatos`

## 4. CLI (`cli/main.py`)

- [x] 4.1 Calcular las obras de metadatos y pasarlas a `generar_secciones`

## 5. Tests

- [x] 5.1 Extracción de obras cuando la entidad es autora (documento y fuente)
- [x] 5.2 Combinación LLM + metadatos sin duplicados y con orígenes correctos
- [x] 5.3 El prompt de resumen contiene la instrucción de exhaustividad
- [x] 5.4 Truncado del perfil a 3000 caracteres
- [x] 5.5 Frontmatter con `origen: metadatos` y `origen: ia`
- [x] 5.6 Actualizar las aserciones de obras al nuevo contrato
- [x] 5.7 Títulos genéricos (`Título del documento`) no aparecen como obras

## 6. Verificación

- [x] 6.1 `.venv/bin/python -m pytest tests/ -q` en verde
- [x] 6.2 `openspec validate improve-profile-completeness --strict`
- [x] 6.3 Smoke real del perfil de Murray N. Rothbard (≥6 obras, varias con `origen: metadatos`)
