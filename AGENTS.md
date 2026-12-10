# AGENTS.md — Reglas de trabajo para agentes de IA en OpenCurator

Instrucciones para cualquier agente (OpenCode, Claude Code, etc.) que trabaje
en este repositorio. Léelas antes de tocar código.

## El proyecto en un párrafo

OpenCurator es una herramienta CLI de curación de conocimiento asistida por
LLM. Filosofía: **el modelo propone, el código valida, el humano cura**.
Ninguna salida de modelo se persiste sin filtrado/verificación en el core, y
todo artefacto es revisable por el curador. Agnóstica de dominio: el mismo
esquema sirve para documentos descriptivos (libros, artículos) y normativos
(criterios de trabajo).

## Arquitectura

- `core/`: dominio puro. Sin Rich, sin Typer, sin LLM, sin `config.yaml`.
  I/O solo en las funciones de escritura designadas (`añadir_nota`,
  `añadir_relacion`, `dividir_en_capitulos`, `exportar_obsidian`,
  `crear_criterio`, `eliminar_documento`, ...).
- `cli/`: adapter delgado (Typer + Rich). Parsea argumentos, carga config
  solo cuando el comando necesita LLM, delega en core y renderiza.
  Cero lógica de negocio.
- `mcp_server/`: servidor MCP delgado. Herramientas 1:1 con funciones core.
  Nunca lanza excepciones al cliente: errores como string `Error: ...`.
- `schemas/`: contratos Pydantic con `extra="forbid"`. Conjuntos cerrados como
  `Literal` alimentados por constantes que son fuente única de verdad
  (`TIPOS_RELACION`, `NIVELES_CRITERIO`).
- `tests/`: pytest. Todo change añade tests de core y de CLI.

## Disposición de datos del proyecto usuario

- `00_inbox/` y `10_docs/`: documentos indexados (lo único que recorre
  `rutas_documentos`).
- `00_inbox/<id>/`: capítulos de un split. NO indexados (glob no recursivo).
- `_meta/`: artefactos generados (glosario, perfiles, citas, candidates).
  No indexados.
- `_export/`: vistas de presentación (Obsidian). No indexados, regenerables.

## Flujo OpenSpec (obligatorio)

1. FASE 1: crear el change (proposal, design, tasks, deltas) y validar con
   `openspec validate <change> --strict`. NO implementar hasta aprobación.
2. FASE 2: implementar + tests. `pytest tests/ -q` en verde y revalidar.
3. `openspec archive <change>`.

### Reglas de deltas

- `MODIFIED`: header EXACTO del requirement tal como existe hoy en
  `openspec/specs/<capability>/spec.md`. Copia headers reales con
  `grep "^###" openspec/specs/<capability>/spec.md` ANTES de escribir.
- Renombrar un requirement: `REMOVED` (header viejo + Reason + Migration) más
  `ADDED` (header nuevo + texto completo). NUNCA `MODIFIED` con un header que
  no existe en la base.
- Requirement nuevo en capability existente: `ADDED`.
- Nombra changes sin prefijo de fecha; la herramienta la añade al archivar.

## Códigos de salida y mensajes

- 0: éxito, y también "no hay nada que hacer" (mensaje amarillo).
  "Sin resultados" NUNCA es error.
- 2: error de ejecución (mensaje rojo `Error: ...`).
- Verde `✓ ...` éxito; amarillo `Aviso: ...` / `No se ...` aviso;
  rojo `Error: ...`.
- Proyecto no inicializado: rojo sugiriendo `oc init`, exit 2.
- Config ausente cuando el comando necesita LLM: rojo sugiriendo `oc setup`,
  exit 2.

## Invariantes que no se rompen

- Toda reescritura de frontmatter preserva el cuerpo Markdown byte a byte
  (patrón `to_frontmatter()` + cuerpo).
- Ninguna salida de LLM se persiste sin verificación en core (tipos
  canónicos, documentos existentes, umbrales, verificación literal de citas).
- JSON de LLM irrecuperable = `ValueError`, nunca lista vacía: un fallo de
  parseo no debe parecer "no hay resultados".
- Determinismo: orden estable en toda salida (conteo desc, luego valor asc,
  o el orden que especifique cada comando). No depender de orden de
  dict/set.
- Los comandos de consulta no escriben nada; `--dry-run` no escribe nada.
- Duplicados e idempotencia: aviso amarillo y exit 0, no error.

## Estilo

- Mensajes de usuario y nombres de función en español (`añadir_nota`,
  `leer_metadatos`, `detectar_candidatos`).
- Modelos Pydantic con `model_config = {"extra": "forbid"}`.
- Dataclasses congeladas para resultados de core puro.
- Docstrings citando la spec que define el comportamiento.
- Sin dependencias nuevas sin justificación en el design del change.

## Tests

- `pytest tests/ -q` en verde antes de cerrar FASE 2.
- Core: fixtures de proyecto temporal y LLM mockeado; CLI: runner de Typer
  afirmando mensajes exactos y exit codes.
- Un test en rojo no se "arregla" debilitando el assert: si el comportamiento
  cambió, se actualiza primero la spec.

## Commits

- Un change OpenSpec = un commit con código, tests y artefactos openspec
  (el change y las specs base actualizadas al archivar).
- Conventional Commits: `feat:`, `fix:`, `chore:`, `docs:`; el cuerpo resume
  las decisiones de diseño.

## Mapa de comandos actual

init · setup · ingest · normalize · deduplicate · validate · checknames ·
rename · split (--llm/--pattern/--from-index) · search · note · stats ·
review-works · generate (glossary|profile|quotes|criterion) · link ·
detect-candidates · analyze-relations (--candidates) · review-relations ·
export obsidian · remove (--cascade) · mcp
