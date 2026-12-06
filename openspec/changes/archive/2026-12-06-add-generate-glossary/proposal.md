## Why

`generate glossary` es hoy un stub. Con la ingesta masiva los conceptos quedan
dispersos en los frontmatters de `00_inbox/` y `10_docs/` sin una vista
unificada: no hay forma de consultar qué términos se han curado ni a qué
documentos apuntan.

## What Changes

- `generate glossary` pasa de stub a implementación real que escribe
  `_meta/glosario.md`.
- Nueva capa `core/generation/`: agrupación de conceptos, construcción de
  contexto por término, generación de definiciones con el LLM inyectado y
  renderizado del Markdown (lógica pura, sin Rich/Typer).
- Términos agrupados por clave slug ("Socialismo" y "socialismo" = un término),
  encabezado en la forma original más frecuente (desempate: mayúscula inicial),
  orden alfabético, referencias como rutas relativas desde `_meta/`, y conceptos
  en un solo documento marcados con `*(concepto en un solo documento)*`.
- Progreso con Rich durante la generación de definiciones (una llamada al LLM
  por concepto).

## Capabilities

### New Capabilities
- `core-generation`: extracción y renderizado del glosario (agrupación, contexto,
  definiciones LLM, formato de salida).

### Modified Capabilities
- `cli-layer`: el requisito del grupo `generate` deja de describir el stub de
  `glossary` y exige la generación real de `_meta/glosario.md` (el stub de
  `profile` no cambia).

## Impact

- Nuevos: `core/generation/{__init__,glossary}.py`,
  `tests/core/generation/test_glossary.py`,
  `tests/cli/test_generate_glossary.py`,
  `openspec/changes/add-generate-glossary/`.
- Modificados: `cli/main.py` (`generate_glossary` real + progreso), baseline
  `openspec/specs/cli-layer/spec.md` al archivar.
- Sin cambios en `core/ingestion`, esquemas ni config. Sin dependencias nuevas.
