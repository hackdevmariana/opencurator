# Tasks: add-checknames

## 1. Artefactos

- [x] 1.1 Crear proposal.md, design.md, tasks.md y el delta de cli-layer
- [x] 1.2 Validar con `openspec validate add-checknames --strict` (aprobado con 2 correcciones)

## 2. Implementación (`cli/main.py`)

- [ ] 2.1 `_vista_contenido` (cuerpo sin frontmatter, líneas según terminal, `…` al truncar)
- [ ] 2.2 `_validar_nombre` (vacío, `CARACTERES_PELIGROSOS`, final en espacio/`_`, `.md` final)
- [ ] 2.3 `_pedir_nombre` con re-pregunta y confirmación de sobrescritura
- [x] 2.4 Comando `checknames` con menú 1-5, `--dry-run`, `--directory`, `--limit` y error sin TTY (exit 2)
- [x] 2.6 `_actualizar_id_frontmatter` que resincroniza `id:` con `slugificar` tras renombrar
- [ ] 2.5 Resumen final con los 5 contadores y exit 0

## 3. Tests (`tests/cli/test_checknames.py`)

- [ ] 3.1 Opción 1 (mantener) no renombra
- [ ] 3.2 Opción 2 (cambiar) renombra con el nombre nuevo
- [ ] 3.3 Opción 3 (modificar) renombra con el nombre editado
- [ ] 3.4 `--dry-run` no renombra y muestra el destino
- [ ] 3.5 Validación: rechaza caracteres problemáticos y re-pregunta
- [ ] 3.6 `--limit 2` procesa solo dos archivos
- [ ] 3.7 Sin TTY → exit 2
- [x] 3.8 Colisión rechazada → re-pregunta el nombre
- [x] 3.9 Tras renombrar, el `id:` del frontmatter coincide con el nombre
- [x] 3.10 Opción 3 con Enter/nombre idéntico → mantenidos++

## 4. Verificación

- [ ] 4.1 `pytest tests/ -q` en verde sin romper tests existentes
- [ ] 4.2 Smoke: sin TTY el comando sale con 2 y un directorio inexistente falla con 2
