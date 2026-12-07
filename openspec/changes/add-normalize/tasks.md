# Tasks: add-normalize

## 1. Artefactos

- [x] 1.1 Crear proposal.md, design.md, tasks.md y el delta de cli-layer
- [ ] 1.2 Validar con `openspec validate add-normalize --strict` y esperar la aprobación del usuario

## 2. Núcleo (`core/cleaning.py`)

- [ ] 2.1 `_eliminar_paginacion` (líneas solo de dígitos + colapso de espacios/saltos, fuera de código)
- [ ] 2.2 `_unir_lineas` (guiones silábicos/compuestos, unión de líneas con regla 3 blindada)
- [ ] 2.3 `limpiar_contenido` (composición de ambas)
- [ ] 2.4 `actualizar_hash_cuerpo` con `DocumentoMetadata.calcular_hash` y reconstrucción sin pérdida

## 3. CLI (`cli/main.py`)

- [ ] 3.1 Comando `normalize [ruta]` con `--page-numbering`, `--line-breaks` y `--dry-run`
- [ ] 3.2 Split de frontmatter, aviso `Omitido:` y salto de archivos rotos
- [ ] 3.3 Diff unificado en `Panel` para `--dry-run`
- [ ] 3.4 Resumen `Archivos procesados: N · Modificados: M` y exit 0 / ruta inexistente exit 2

## 4. Tests

- [ ] 4.1 `tests/core/test_cleaning.py`: gato, Pérez-Reverte, página 42, unión de líneas, hash cambia, markdown y código intactos
- [ ] 4.2 `tests/cli/test_normalize.py`: `--dry-run`, `--page-numbering`, `--line-breaks`, sin opciones, archivo individual, directorio, sin frontmatter

## 5. Verificación

- [ ] 5.1 `pytest tests/ -q` en verde sin romper tests existentes
- [ ] 5.2 Smoke: `oc normalize --dry-run` sobre un documento real y `oc normalize /ruta/inexistente` → exit 2
