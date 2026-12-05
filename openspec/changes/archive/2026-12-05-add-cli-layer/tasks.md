# Tasks: add-cli-layer

## 1. Artefactos

- [x] 1.1 Crear proposal.md con las 4 capacidades (2 nuevas, 2 modificadas)
- [x] 1.2 Crear los delta specs y validar con `openspec validate add-cli-layer --strict`
- [x] 1.3 Crear design.md
- [x] 1.4 Crear tasks.md

## 2. Schema y core

- [x] 2.1 Añadir `DocumentoMetadata.desde_markdown` y sus 3 tests de round-trip/error
- [x] 2.2 Extender `ensamblar_documento` con `procesamiento`/`generacion` opcionales y sus tests
- [x] 2.3 Añadir `calcular_hash_archivo` y su test
- [x] 2.4 Crear `core/llm/ollama.py` (`OllamaProvider` con cliente inyectable) y sus 4 tests

## 3. CLI

- [x] 3.1 Crear `cli/__init__.py`, `cli/config.py` y `cli/llm.py`
- [x] 3.2 Crear `cli/main.py` con `init`, `ingest pdf`, `ingest url`, `validate` y el decorador de errores
- [x] 3.3 Crear `pyproject.toml` con el script `oc` e instalar en editable (o fallback `python -m cli`)

## 4. Tests de la CLI

- [x] 4.1 Crear `tests/cli/test_cli.py` cubriendo salida, exit codes 0/1/2 y ausencia de tracebacks

## 5. Verificación

- [x] 5.1 Ejecutar `.venv/bin/python -m pytest tests/ -v` y dejar la suite en verde
- [x] 5.2 Ejecutar `openspec validate add-cli-layer --strict`
- [x] 5.3 Confirmar `openspec status` con 4/4 artefactos completos
