# Tasks: add-doc-autor

## 1. Artefactos

- [x] 1.1 Crear proposal.md, design.md y tasks.md
- [x] 1.2 Crear los delta specs (`documento-schema`, `core-ingestion`) y validar con `openspec validate add-doc-autor --strict`

## 2. Esquema

- [x] 2.1 Añadir `autor: Optional[List[str]] = None` a `DocumentoMetadata`
- [x] 2.2 Verificar round-trip por frontmatter y que documentos sin `autor` no cambian

## 3. Extracción

- [x] 3.1 Añadir `autor` a la lista de claves y al ejemplo few-shot del prompt
- [x] 3.2 Validar/coaccionar `autor` en `extraer_metadatos` (ausente → None, string → [string], `[]` se conserva)

## 4. Ensamblado

- [x] 4.1 Propagar `autor` a la raíz y espejarlo en `fuentes[0].autor` sin sobreescribir

## 5. Documentación

- [x] 5.1 Actualizar `docs/DATA_MODEL.md` (modelo raíz y ejemplo de frontmatter)

## 6. Tests

- [x] 6.1 Tests de esquema (default None, round-trip, string rechazado)
- [x] 6.2 Tests de metadatos (extracción, ausencia, coerción, prompt)
- [x] 6.3 Tests de ensamblado (raíz + espejo, sin sobreescritura)

## 7. Verificación

- [x] 7.1 Ejecutar `.venv/bin/python -m pytest tests/ -q` y dejar la suite en verde
- [x] 7.2 Ejecutar `openspec validate add-doc-autor --strict`
- [x] 7.3 Confirmar `openspec status --change add-doc-autor` con 4/4 artefactos
