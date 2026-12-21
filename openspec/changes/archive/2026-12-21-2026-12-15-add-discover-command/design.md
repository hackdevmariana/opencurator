# Design: add-discover-command

## Context
`generate profile` acepta UNA entidad por invocación (`nombre_entidad: str`),
así que el script propuesto lleva una línea por autor. `DocumentoMetadata`
tiene `extra="forbid"` y no conoce `entidades:` → el campo debe existir en el
schema. Patrón de reescritura de frontmatter ya establecido:
`DocumentoMetadata.desde_markdown` + `to_frontmatter()` + cuerpo
(`añadir_nota`, `core/query.py:398`), que preserva el cuerpo y no toca
`fecha_modificacion` ni `hash_cuerpo`.

## Decisions

1. **Copiloto**: el comando NUNCA crea perfiles; solo analiza, propone e
   (con `--apply`) inyecta frontmatter. El script propuesto incluye solo
   autores/pensadores (una línea por entidad):
   `oc generate profile --skip-existing "<nombre>"`.
2. **Dry-run por defecto**: sin `--apply` no se escribe nada; tabla Rich
   `Archivo | Autores | Obras | Conceptos`, script propuesto y hint
   `Para aplicar: oc discover <directorio> --apply`. Con entidades
   pendientes → exit 1; sin entidades → amarillo
   `No se detectaron entidades` → exit 0; sin .md → amarillo
   `No hay archivos Markdown` → exit 0.
3. **`--apply` inyecta `entidades:`**: unión de las existentes con las
   detectadas, dedup case-insensitive, orden alfabético estable; si no hay
   nada nuevo el archivo NO se reescribe (amarillo `sin cambios`). Cuerpo
   byte a byte; `fecha_modificacion` y `hash_cuerpo` intactos (precedente
   `añadir_nota`). Resumen verde `✓ N documentos actualizados` + script;
   errores → amarillo + exit 1; limpio → 0.
4. **Schema**: `entidades: List[str] = Field(default_factory=list)` en la
   sección Classification de `DocumentoMetadata` + delta `documento-schema`
   ADDED (precedentes: `autor`, `notas`). Los documentos existentes siguen
   validando (default vacío); `extra="forbid"` sigue rechazando lo demás.
5. **Solo `.md` no recursivos** directos del directorio; otras extensiones →
   recuento amarillo ignorado. Archivos sin frontmatter válido → se omiten
   con aviso amarillo sin llamada al LLM (no se pueden inyectar).
6. **Filtro de ruido en el prompt**: ignorar nombres propios incidentales
   ("Juan comentó…"); centrarse en Autores/Pensadores, Obras y Conceptos
   Técnicos. JSON estricto `{"autores": [...], "obras": [...],
   "conceptos": [...]}`; JSON irrecuperable, claves ausentes o valores no
   listas de strings → `ValueError` por archivo → amarillo, el lote continúa
   y ese archivo queda intacto (nunca fallback silencioso).
7. **Config**: sin init requerido (directorio externo), pero `config.yaml`
   en el cwd obligatorio → `load_config()` → rojo exit 2 (mensaje sugiere
   `oc setup`). Orden: validar directorio → config/LLM → escanear →
   clasificar → tabla → mover/inyectar si `--apply`.
8. **Core**: `core/discovery.py` (plano, como `query.py`). Funciones puras
   `prompt_descubrimiento(texto)`, `descubrir_entidades(texto, llm) ->
   EntidadesDescubiertas` (dataclass congelada) y
   `fusionar_entidades(existentes, nuevas) -> list[str]`; I/O designada en
   `inyectar_entidades(ruta, detectadas) -> bool` (False = sin cambios).
   Truncado del texto a `MAX_CHARS_DESCUBRIMIENTO = 6000`.
9. **Exit codes**: cualquier error por archivo → exit 1 (parcial, estilo
   glossary); dry-run con pendientes → 1; nada que hacer / limpio → 0;
   directorio o config ausentes → 2.
10. **Spec**: 3 deltas ADDED (cli-layer, core-discovery capability nuevo,
    documento-schema). Sin MODIFIED. MCP out of scope (como triage).
11. **Determinismo**: archivos ordenados por nombre; entidades y script
    ordenados alfabético (casefold); dedup estable.
12. **Tests**: core puro con FakeLLM + fixtures temporales; CLI con runner
    Typer, mensajes exactos y exit codes. Basenames únicos:
    `tests/core/test_discovery.py`, `tests/cli/test_discover_command.py`.

## Risks / Trade-offs
- Reescribir el frontmatter reordena claves al orden canónico del schema
  (patrón ya aceptado por `añadir_nota`); el cuerpo se preserva byte a byte.
- `entidades: []` aparecerá en reescrituras futuras de documentos sin
  entidades (mismo comportamiento que `tags: []`).
- LLM puede mezclar obras en autores → el filtro de ruido y las tres listas
  separadas limitan el daño; el curador revisa antes de pegar el script.
- Documentos muy largos se truncan a 6000 chars (portada/intro bastan para
  entidades).
