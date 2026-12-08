# Tasks: add-note-command

## 1. Artefactos (FASE 1)

- [x] 1.1 Crear proposal.md, design.md, tasks.md y deltas (documento-schema ADDED, core-query MODIFIED, cli-layer ADDED + MODIFIED)
- [x] 1.2 Validar con `openspec validate add-note-command --strict` y esperar aprobación del usuario

## 2. Fase 2 — schema (tras aprobación)

- [ ] 2.1 `schemas/documento.py`: modelo `Nota` (`fecha: str`, `contenido: str` no vacío, `extra="forbid"`) y campo `notas: list[Nota] = Field(default_factory=list)`
- [ ] 2.2 Tests: `notas` por defecto `[]`, round-trip `to_frontmatter`/`desde_markdown`, `contenido` vacío y campos desconocidos rechazados

## 3. Fase 2 — core (tras aprobación)

- [ ] 3.1 `core/query.py`: `añadir_nota` (añade nota con fecha UTC ISO-8601 y preserva el cuerpo) y `leer_notas` (orden de guardado, `[]` sin notas)
- [ ] 3.2 `core/query.py`: `_texto_de_campo("texto")` incluye el contenido de las notas
- [ ] 3.3 `core/query.py`: campo `notas_totales: int` en `Estadisticas` y cálculo en `estadisticas`
- [ ] 3.4 Tests `tests/core/test_query.py`: añadir nota (apéndice, cuerpo intacto, doc desconocido → `FileNotFoundError`, contenido en blanco → `ValueError`), `leer_notas` (orden, lista vacía), búsqueda que casa contenido de nota, `notas_totales`

## 4. Fase 2 — CLI (tras aprobación)

- [ ] 4.1 `cli/main.py`: comando `note` (`documento`/`contenido` opcionales, `--file`, prompts, mensaje `Nota añadida a <documento>`, `@_manejar_errores`)
- [ ] 4.2 `cli/main.py`: línea `Notas totales: N` en `_panel_documentos`
- [ ] 4.3 Tests `tests/cli/test_note.py`: con argumentos, interactivo (CliRunner `input=`), `--file`, contenido vacío → exit 2, doc desconocido → exit 2, proyecto sin inicializar → exit 2, mensaje de éxito y exit 0
- [ ] 4.4 Test de stats: el panel `Documentos` muestra `Notas totales` con el recuento correcto

## 5. Fase 2 — docs (tras aprobación)

- [ ] 5.1 `docs/CLI_SPEC.md`: sección `oc note` y línea `Notas totales` de `oc stats`
- [ ] 5.2 `docs/DATA_MODEL.md`: modelo `Nota` y campo `notas`

## 6. Verificación

- [ ] 6.1 `pytest tests/ -q` en verde
- [ ] 6.2 `openspec validate add-note-command --strict` en verde
