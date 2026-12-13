# Tasks: add-rename-pdfs

## 1. Artefactos (FASE 1)
- [x] 1.1 Crear proposal.md, design.md, tasks.md y los deltas
      (cli-layer ADDED `oc rename-pdfs`; core-extraction NEW capability)
- [x] 1.2 Validar con `openspec validate 2026-12-12-add-rename-pdfs --strict`
      y esperar la aprobación del usuario para la Fase 2

## 2. Fase 2 — implementación (tras aprobación)
- [x] 2.1 Dependencias: añadir `pypdf` a `requirements.txt` y `pyproject.toml`
- [x] 2.2 `core/extraction/`: paquete nuevo con `ExtraccionPdf`,
      `ErrorExtraccion`, `extraer_metadatos_pdf(ruta, llm)` y
      `construir_nombre_pdf(autor, titulo)`
- [x] 2.3 `cli/main.py`: comando `rename-pdfs` (dry-run por defecto,
      `--apply`, `--model`, tabla Original/Propuesto/Estado, mensajes y
      exit codes exactos)
- [x] 2.4 Tests de core (`tests/core/extraction/test_pdf_metadata.py`):
      JSON válido, JSON inválido, campos vacíos, PDF sin texto, error de
      transporte propaga, formato del nombre (tildes, espacios, `__`)
- [x] 2.5 Tests de CLI (`tests/cli/test_rename_pdfs.py`): dry-run no
      renombra y muestra la tabla, `--apply` renombra al nombre propuesto,
      `⚠️ Revisar manualmente` no renombra, destino existente no se pisa,
      directorio inexistente exit 2, LLM caído exit 2, sin PDFs amarillo
      exit 0

## 3. Verificación
- [x] 3.1 `pytest tests/ -q` en verde (sin romper los existentes)
- [x] 3.2 `openspec validate 2026-12-12-add-rename-pdfs --strict` en verde
- [x] 3.3 Regenerar `docs/commands.md` con `scripts/generate_docs.py`
