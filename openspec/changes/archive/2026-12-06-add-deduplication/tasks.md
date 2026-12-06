# Tasks: add-deduplication

## 1. Artefactos

- [x] 1.1 Crear proposal.md, design.md, tasks.md y los deltas de core-generation y cli-layer
- [x] 1.2 Validar con `openspec validate add-deduplication --strict` y esperar la aprobación del usuario

## 2. Deduplicación de obras (`core/generation/profile.py`)

- [x] 2.1 Añadir `MIN_OBRAS_DEDUP = 5` y `prompt_deduplicar_obras` (lista numerada, JSON `duplicados`, solo español)
- [x] 2.2 Implementar `deduplicar_obras(obras, llm, on_aviso=None)` con union-find, preferencia `metadatos` y fallo no fatal
- [x] 2.3 Llamarla en `generar_secciones` tras combinar obras (normal y `--quick`), solo si la sección es una lista

## 3. Comando `oc deduplicate` (`cli/main.py`)

- [x] 3.1 Implementar `agrupar_por_hash` y la carga tolerante de documentos (omitir inválidos con aviso amarillo)
- [x] 3.2 Añadir `_es_interactivo()` y el comando con `--remove-oldest` y `--dry-run`
- [x] 3.3 Selección interactiva con Panel numerado y `Prompt.ask` restringido a las opciones
- [x] 3.4 Resumen final `Eliminados: N archivos · Conservados: M archivos` y exit codes 0/1/2

## 4. Tests

- [x] 4.1 5+ obras con traducciones → lista deduplicada conservando el orden
- [x] 4.2 <5 obras → no se llama al LLM y la lista no cambia
- [x] 4.3 Preferencia `origen: metadatos` sobre `origen: ia`
- [x] 4.4 Fallo del LLM / JSON inválido → lista original y aviso no fatal
- [x] 4.5 Integración en `generar_secciones` (3 metadatos + 2 LLM = 5 → deduplica)
- [x] 4.6 `deduplicate`: 2 duplicados + 1 distinto → un grupo
- [x] 4.7 `deduplicate --dry-run` no borra y exit 1
- [x] 4.8 `deduplicate --remove-oldest` conserva el más antiguo y exit 0
- [x] 4.9 `deduplicate` sin duplicados → exit 0
- [x] 4.10 `deduplicate` interactivo con `CliRunner(input="2\n")` y `_es_interactivo` monkeypatcheado
- [x] 4.11 Sin TTY se comporta como `--remove-oldest`

## 5. Verificación

- [x] 5.1 `pytest tests/ -q` en verde sin romper tests existentes
- [x] 5.2 Smoke: perfil de Rothbard colapsa «The Ethics of Liberty» y `oc deduplicate --dry-run` no borra nada
