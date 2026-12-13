# Tasks: add-author-normalization-rename-pdfs

## 0. Precondición
- [x] 0.1 Archivar `add-rename-pdfs` (`openspec archive 2026-12-12-add-rename-pdfs -y`)
      para que `core-extraction` y el requisito `rename-pdfs` existan en la base

## 1. Artefactos (FASE 1)
- [x] 1.1 Crear proposal.md, design.md, tasks.md y los deltas
      (core-generation MODIFIED, core-extraction ADDED, cli-layer MODIFIED)
- [x] 1.2 Validar con `openspec validate 2026-12-12-add-author-normalization-rename-pdfs --strict`
      y esperar la aprobación del usuario para la Fase 2

## 2. Fase 2 — implementación (tras aprobación)
- [x] 2.1 `core/extraction/author_normalizer.py`:
      `normalizar_autor_desde_perfiles(autor, perfiles_dir)` (solo lectura,
      clave exacta case-insensitive/sin tildes, entidad + variantes)
- [x] 2.2 `core/generation/profile.py`: `renderizar_markdown` preserva la
      lista `variantes` del archivo destino si ya existe
- [x] 2.3 `cli/main.py`: integrar en `rename-pdfs` (estado
      `⚠️ Autor no normalizado`, Propuesto `-`, resumen amarillo exacto)
- [x] 2.4 Tests de core: coincidencia por entidad, por variantes, sin
      coincidencia → None, perfil sin variantes, directorio inexistente,
      case/acentos
- [x] 2.5 Tests de generación: regenerar un perfil conserva `variantes`
      previas; perfil nuevo no inventa `variantes`
- [x] 2.6 Tests de CLI: actualizar los existentes con fixture de perfil +
      nuevos (estado nuevo, resumen con conteo, ejemplo canónico
      Joseph_Alois_Schumpeter, sin directorio de perfiles)

## 3. Verificación
- [x] 3.1 `pytest tests/ -q` en verde (sin romper los existentes)
- [x] 3.2 `openspec validate 2026-12-12-add-author-normalization-rename-pdfs --strict` en verde
