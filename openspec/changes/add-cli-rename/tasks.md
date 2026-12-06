# Tasks: add-cli-rename

## 1. Artefactos

- [x] 1.1 Crear proposal.md, design.md y tasks.md
- [x] 1.2 Crear el delta de `cli-layer` y validar con `openspec validate add-cli-rename --strict`

## 2. Normalización (`cli/rename.py`)

- [x] 2.1 Implementar `normalizar_nombre` (3 pasos + `splitext`, sin tocar tildes/mayúsculas)
- [x] 2.2 Implementar `planificar` con sufijado numérico (`glob`) y protección de nombres ocupados
- [x] 2.3 Implicar la aplicación ordenada y el fallback temporal para ciclos

## 3. Comando (`cli/main.py`)

- [x] 3.1 Registrar `oc rename <ruta>` con `--all`, `--dry-run` y `--yes`
- [x] 3.2 Selección de archivos: archivo único, directorio (solo PDF), `--all` (salvo YAML y dotfiles)
- [x] 3.3 Tabla Rich `Antes`/`Después`, resumen y confirmación (YAML individual y ruta inexistente → exit 2)

## 4. Tests (`tests/cli/test_rename.py`)

- [x] 4.1 Los 6 ejemplos de transformación
- [x] 4.2 Tildes, mayúsculas y espacios múltiples conservados
- [x] 4.3 `--dry-run` no modifica archivos
- [x] 4.4 Colisión en el lote y con archivo existente → sufijo numérico
- [x] 4.5 Directorio (solo PDF) y `--all` (excluye YAML y dotfiles)
- [x] 4.6 Confirmación sin `--yes`, YAML individual y ruta inexistente

## 5. Verificación

- [x] 5.1 Ejecutar `.venv/bin/python -m pytest tests/ -q` y dejar la suite en verde
- [x] 5.2 Ejecutar `openspec validate add-cli-rename --strict`
- [x] 5.3 Smoke manual en `mktemp -d` con los ejemplos y los flags
