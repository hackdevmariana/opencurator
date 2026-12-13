# Tasks: improve-rename-pdfs-accuracy

## 1. Artefactos (FASE 1)
- [x] 1.1 Crear proposal.md, design.md, tasks.md y el delta core-extraction
      (2 MODIFIED: prompt con nombre de archivo y regla autor≠tema; fallback
      por subcadena ≥ 5 caracteres con unicidad)
- [x] 1.2 Validar con `openspec validate 2026-12-13-improve-rename-pdfs-accuracy --strict`
      y esperar la aprobación del usuario para la Fase 2

## 2. Fase 2 — prompt de extracción
- [x] 2.1 En `core/extraction/pdf_metadata.py`, pasar el stem del fichero como
      contexto y sustituir el bloque `PISTA` por la regla CRITICAL (autor que
      escribió el documento, no el tema; `Mueller - Menger.pdf` → Mueller;
      campos vacíos si no está seguro)
- [x] 2.2 Tests en `tests/core/extraction/test_pdf_metadata.py`: el prompt
      contiene el stem (`Mueller - Menger`) y la regla CRITICAL

## 3. Fase 2 — normalización de autores
- [x] 3.1 En `core/extraction/author_normalizer.py`, añadir el fallback por
      subcadena sobre `entidad` tras el match exacto: ambas direcciones,
      `min(len) >= 5`, un único candidato → `entidad`, varios → `None`
- [x] 3.2 Tests en `tests/core/extraction/test_author_normalizer.py`:
      `Anaxágoras` → `Anaxágoras de Clazomene`; entidad contenida en el autor;
      `A` no casa con `Aristóteles`; `Anderson` → `Terry L. Anderson`;
      ambigüedad → `None`; los tests existentes siguen en verde

## 4. Verificación
- [x] 4.1 `pytest tests/ -q` en verde
- [x] 4.2 `openspec validate 2026-12-13-improve-rename-pdfs-accuracy --strict` en verde
