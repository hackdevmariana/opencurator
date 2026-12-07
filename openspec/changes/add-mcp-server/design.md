## Context

La CLI ya lee y valida documentos, pero esa lógica vive en `cli/main.py`
(`_documentos_del_proyecto()`, bucle de `validate`, helpers de dedup). Para
exponer la base a agentes MCP sin duplicar reglas, esas consultas deben ser
funciones puras en `core/` y tanto la CLI como el servidor MCP deben llamarlas.

## Goals / Non-Goals

**Goals**
- Extraer consultas a `core/query.py` y refactorizar la CLI sin cambiar su
  comportamiento.
- Exponer 6 herramientas MCP de solo lectura, 1:1 con funciones de `core/`.
- Servidor por stdio, sin contaminar stdout y con errores como `"Error: ..."`.

**Non-Goals**
- Herramientas MCP de escritura/ingesta/normalización (requieren revisión de
  riesgo; futuras fases).
- Autenticación, servidor HTTP/SSE o multi-proyecto.
- Mover `agrupar_por_hash`/`deduplicate` logic a core (spec propia ya existe).

## Decisions

### Módulo `core/query.py` (puro)

Tipos `frozen dataclass` (sin dependencia de Rich/Typer):
- `ResumenDocumento(id, titulo, tipo, estado_revision, ruta_relativa)`
- `ResultadoBusqueda(id, titulo, snippet)`

Funciones (primer arg `base: Path`):
- `rutas_documentos(base) -> list[Path]`: `00_inbox`+`10_docs` bajo `base`,
  ordenadas; si ninguno existe → `FileNotFoundError` con el mismo mensaje que
  usa hoy la CLI («Ejecuta 'oc init' primero»). Permite refactor sin cambio.
- `listar_documentos(base, tipo=None) -> list[ResumenDocumento]`: parsea con
  `DocumentoMetadata.desde_markdown`; **omite** archivos con frontmatter
  inválido (la validación la cubre `validate`); filtra por `tipo`; orden por
  `id`; `estado_revision = doc.revision.estado`.
- `leer_documento(base, id_o_nombre) -> tuple[DocumentoMetadata, str]`:
  resuelve por `id` exacto y luego por stem; `FileNotFoundError` si no hay;
  cuerpo = `split("---",2)[2].strip()`.
- `leer_metadatos(base, id_o_nombre) -> DocumentoMetadata`.
- `buscar_documentos(base, consulta, campo="texto") -> list[ResultadoBusqueda]`:
  `campo ∈ {texto,tags,conceptos,autor}`. «texto» busca en **título + cuerpo**.
  Búsqueda insensible a mayúsculas y tildes: normaliza con NFD (sin marcas
  combinantes) + casefold y mantiene un mapa de índices para recortar el
  snippet (~200 chars) del texto original. Campo inválido → `ValueError`.
- `leer_glosario(base) -> list[EntradaGlosario]`: lee `_meta/glosario.md`;
  definiciones vía `parsear_glosario` y **título original** de cada `### `
  asociado por `slugificar(titulo) == clave`; `variantes=[]`,
  `referencias=[]`; ausente → `FileNotFoundError`.
- `leer_perfil(base, entidad_o_slug) -> str | None`: slug con
  `DocumentoMetadata.generar_id` (coherente con la generación); `None` si falta.

### Refactor CLI (cero cambio de comportamiento)

`_documentos_del_proyecto()` se convierte en wrapper de
`rutas_documentos(Path.cwd())`. `validate` reemplaza su bucle inline de
descubrimiento por `rutas_documentos` y conserva tabla, conteo y exit 1.

### Servidor MCP (`mcp_server/server.py`)

- `build_server(base: Path) -> FastMCP`: instancia `FastMCP("opencurator",
  instructions=...)` y registra las 6 herramientas con `@mcp.tool()`. Cada
  handler: docstring en español + llamada única a `core.query` + `try/except
  Exception` que devuelve `f"Error: {exc}"`. ≤10 líneas de lógica.
- `run(base: Path) -> None`: `build_server(base).run(transport="stdio")`.
- `get_glossary` filtra por `slugificar(termino)` cuando se pasa `termino`
  (2 líneas, sin lógica de negocio).
- `get_profile` traduce `None` a `"Error: No existe perfil para '<entidad>'."`.

Paquete llamado `mcp_server/` para **no hacer shadowing** del SDK `mcp`.

### Comando `oc mcp [ruta]`

Importa `mcp_server.server.run` **dentro** de la función (si no, `cli.main`
fallaría sin el extra). Sin el extra (`ImportError`) imprime a **stderr** un
mensaje que incluye `pip install -e '.[mcp]'` y sale con 2. Ruta inexistente
→ exit 2. No emite nada a stdout. El servidor bloquea en stdio.

### Empaquetado

`pyproject.toml`: `[project.optional-dependencies] mcp = ["mcp>=1.2"]` y
`include = ["cli*", "core*", "schemas*", "mcp_server*"]` (el paquete nuevo no
se instalaba con el `include` actual).

## Risks / Trade-offs

- `listar_documentos` omite inválidos (robustez MCP) pero no los señala; `oc
  validate` es la herramienta de diagnóstico. Documentado en la spec.
- El mapa de índices para snippets normaliza por carácter; cubre tildes/ñ, no
  transliteraciones complejas (suficiente para el contenido es/en/pt).
- `core/query.py` lee archivos en cada llamada (sin caché); aceptable para
  volúmenes de este proyecto y mantiene las funciones puras/estadeless.

## Migration Plan

Sin migración de datos. Rollback = quitar `mcp_server/`, el comando y el extra.
El refactor de `cli/main.py` es interno y cubierto por la suite existente.

## Open Questions

Ninguna (término original, omisión de inválidos y búsqueda título+cuerpo ya
decididos).