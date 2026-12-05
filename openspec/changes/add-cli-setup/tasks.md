# Tasks: add-cli-setup

## 1. Artefactos

- [x] 1.1 Crear proposal.md, design.md y tasks.md
- [x] 1.2 Crear los delta specs (cli-layer, llm-providers) y validar con `openspec validate add-cli-setup --strict`

## 2. Configuración tipada

- [x] 2.1 Reescribir `cli/config.py` con `AppConfig`, `LLMConfig`, `ProviderConfig`, `CONFIG_BASICO` anidado y `load_config` con `model_validate`
- [x] 2.2 Actualizar `cli/llm.py` (`crear_llm(config: AppConfig)`) con mensajes accionables
- [x] 2.3 Actualizar `cli/main.py::_generacion` a la estructura tipada y añadir hint de `oc setup` en `init`

## 3. Comando setup

- [x] 3.1 Implementar `oc setup` en `cli/main.py` (`shutil.which`, `ollama list` best-effort, `typer.confirm`/`prompt`, escritura YAML anidada)

## 4. Tests

- [x] 4.1 Crear `tests/cli/test_config.py` (parseo anidado, errores claros, round-trip)
- [x] 4.2 Crear `tests/cli/test_setup.py` (ollama detectado, API externa, sobrescritura)
- [x] 4.3 Actualizar `tests/cli/test_cli.py` y `tests/core/llm/test_ollama.py` al nuevo contrato

## 5. Verificación

- [x] 5.1 Ejecutar `.venv/bin/python -m pytest tests/ -q` y dejar la suite en verde
- [x] 5.2 Ejecutar `openspec validate add-cli-setup --strict`
- [x] 5.3 Confirmar `openspec status` con 4/4 artefactos completos
