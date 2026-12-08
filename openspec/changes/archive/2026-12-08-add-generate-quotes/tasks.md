# Tasks: add-generate-quotes

## 1. Artefactos (FASE 1)

- [x] 1.1 Crear proposal.md, design.md, tasks.md y deltas (cli-layer ADDED, core-generation ADDED)
- [x] 1.2 Validar con `openspec validate add-generate-quotes --strict` y esperar aprobación del usuario

## 2. Fase 2 — core (tras aprobación)

- [x] 2.1 `core/generation/quotes.py`: dataclass congelada `Cita` (texto, documento_id, documento_titulo, autor)
- [x] 2.2 `quotes.py`: `verificar_cita_textual(cita, cuerpo)` (normaliza espacios/saltos, substring literal)
- [x] 2.3 `quotes.py`: `extraer_citas_libro(base, id_documento, llm)` (chunking 10K/1K, 1 llamada por chunk, verificación contra cuerpo completo, dedupe, tope 15)
- [x] 2.4 `quotes.py`: `extraer_citas_tema(base, tema, llm)` (buscar_documentos ≤20, atribución por id, verificación, dedupe) y `renderizar_citas(...)`
- [x] 2.5 Tests `tests/core/generation/test_quotes.py`: verificación literal (real pasa, parafraseo/case/acentos fallan), extracción de libro con chunking, extracción de tema

## 3. Fase 2 — CLI (tras aprobación)

- [x] 3.1 `cli/main.py`: `oc generate quotes <consulta>` con `--book`, `--topic`, `--output`
- [x] 3.2 `cli/main.py`: detección automática de modo (slug exacto → subcadena) y escritura del artefacto con mensajes acordados
- [x] 3.3 Tests `tests/cli/test_generate_quotes.py`: modo libro automático, modo tema automático, `--book`, `--topic`, sin coincidencias, proyecto no inicializado

## 4. Verificación

- [x] 4.1 `pytest tests/ -q` en verde
- [x] 4.2 `openspec validate add-generate-quotes --strict` en verde
