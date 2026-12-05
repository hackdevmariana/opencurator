# Tasks: add-cli-batch-generate

## 1. Artefactos

- [x] 1.1 Crear proposal.md, design.md y tasks.md
- [x] 1.2 Crear el delta spec de `cli-layer` y validar con `openspec validate add-cli-batch-generate --strict`

## 2. Ingesta por lote

- [x] 2.1 Extraer `_procesar_pdf(archivo, config, llm)` y mantener intacta la salida del modo archivo único
- [x] 2.2 Añadir modo directorio a `ingest pdf` (`glob("*.pdf")`, progreso por archivo, tabla Archivo/ID/Título/Estado, exit 0/1/2)
- [x] 2.3 Añadir lote por `.txt` a `ingest url` (una URL por línea, ignorar vacías y `#`) con la misma tabla

## 3. Subcomando generate

- [x] 3.1 Crear `generate_app` y registrarlo en la app principal
- [x] 3.2 Implementar stub `generate glossary` (valida proyecto, cuenta documentos, describe `_meta/glosario.md`)
- [x] 3.3 Implementar stub `generate profile <nombre_entidad>` (slug + descripción del perfil)

## 4. Salida limpia

- [x] 4.1 Mantener/verificar el filtro de `DependencyWarning` de urllib3 antes de los imports de `core`

## 5. Tests

- [x] 5.1 Test de directorio con 2 PDFs (ingesta correcta + tabla)
- [x] 5.2 Test de directorio vacío (exit 2) y de fallo parcial (exit 1, fila de error, el resto se ingiere)
- [x] 5.3 Test de lote URL desde `.txt` (2 URLs)
- [x] 5.4 Tests de stubs `generate glossary`/`generate profile` y de argumento faltante
- [x] 5.5 Test en subproceso de ausencia de `SOCKS`/`DependencyWarning`

## 6. Verificación

- [x] 6.1 Ejecutar `.venv/bin/python -m pytest tests/ -q` y dejar la suite en verde
- [x] 6.2 Ejecutar `openspec validate add-cli-batch-generate --strict`
- [x] 6.3 Confirmar `openspec status --change add-cli-batch-generate` con 4/4 artefactos
