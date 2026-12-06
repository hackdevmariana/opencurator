# Tasks: improve-author-matching

## 1. Artefactos

- [x] 1.1 Crear proposal.md, design.md, tasks.md y el delta de core-generation
- [x] 1.2 Validar con `openspec validate improve-author-matching --strict`

## 2. Normalización (`core/generation/profile.py`)

- [x] 2.1 Implementar `PARTICULAS` y `_normalizar_autor` (tildes, iniciales, partículas)
- [x] 2.2 Implementar `_tokens_autor` y `_coincide_autor` (subconjunto de tokens)

## 3. Matching

- [x] 3.1 Usar `_normalizar_autor` y `_coincide_autor` en `extraer_obras_de_metadatos`
- [x] 3.2 Ampliar `_compilar_patron` con hueco de iniciales/partículas y equivalencia guion/espacio

## 4. Tests

- [x] 4.1 Equivalencias de `_normalizar_autor` (iniciales, partículas, tildes)
- [x] 4.2 Extracción con autor sin iniciales, con partículas y apellido suelto
- [x] 4.3 Negativo: autores distintos no producen obras
- [x] 4.4 Menciones con iniciales, partículas y guiones

## 5. Verificación

- [x] 5.1 `pytest tests/ -q` en verde
- [x] 5.2 Smoke en el proyecto de pruebas (Rothbard con autor sin iniciales)
