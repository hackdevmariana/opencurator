# MCP Server

OpenCurator can expose a knowledge base to MCP (Model Context Protocol)
clients such as Claude Desktop or any agent framework that supports MCP.

## What it is

`oc mcp` starts a **read-only** server over stdio. It exposes six query
tools built on `core.query`: an agent can list, read and search documents and
consult the glossary and entity profiles. The server never writes —
ingestion, generation, renaming and normalisation remain CLI-only commands.

Each tool is a thin wrapper over a `core.query` function (see the
[core-query spec](../openspec/specs/core-query/spec.md) and the
[mcp-layer spec](../openspec/specs/mcp-layer/spec.md)). Errors are never
raised to the client: every failure is returned as a string starting with
`Error: `.

## Installation and startup

The MCP server is an optional extra:

```bash
pip install -e '.[mcp]'
```

The extra is pinned to `mcp>=1.2,<2`: the server uses the v1 API
(`mcp.server.fastmcp.FastMCP`), renamed in mcp 2.x, so the command would fail
with v2.

Start the server with an optional project path (default: the current
working directory):

```bash
oc mcp
oc mcp /path/to/project
```

- stdout is reserved for the MCP protocol; the command never prints to it.
- Startup errors go to stderr.
- Each tool call reads the project from disk, so edits made while the server
  runs are visible on the next call.
- Exit codes: `0` when the server ends normally, `2` when the `mcp` extra is
  missing or the path does not exist.

## Client configuration

Example for an MCP client that launches servers from a JSON configuration
(use the absolute path of the `oc` executable if it is not on `PATH`):

```json
{
  "mcpServers": {
    "opencurator": {
      "command": "oc",
      "args": ["mcp", "/path/to/project"]
    }
  }
}
```

## Tools

| Tool | Arguments | Returns |
|------|-----------|---------|
| `list_documents` | `tipo` (optional) | One line per valid document: `- <id> \| <titulo> \| <tipo> \| <estado_revision> \| <ruta_relativa>`, ordered by id. `(sin documentos)` when the list is empty. |
| `read_document` | `id` (document id or file stem) | Validated YAML frontmatter plus the full Markdown body. |
| `get_document_metadata` | `id` (document id or file stem) | Validated YAML frontmatter only. |
| `search_documents` | `consulta`, `campo` | Matches separated by blank lines as `[<id>] <titulo>` plus a snippet of about 200 characters (100 on each side of the first hit). `campo` is `texto` (default: title and body), `tags`, `conceptos` or `autor`. Case- and accent-insensitive. `(sin coincidencias)` when nothing matches. |
| `get_glossary` | `termino` (optional) | With `termino`, the matching `### <term>` entry; without it, the whole glossary as Markdown sections. |
| `get_profile` | `entidad` (name or slug) | Full Markdown of `_meta/perfiles/<slug>.md`. |

### list_documents

Lists the documents in `00_inbox/` and `10_docs/`. The optional `tipo` filter
matches the frontmatter `tipo` (for example `fuente`). Documents with invalid
frontmatter are skipped.

```text
list_documents()

- camino-de-servidumbre-friedrich-a-hayek | Camino de servidumbre | fuente | borrador | 00_inbox/Camino_de_servidumbre__Friedrich_A_Hayek.md
- competencia-y-empresarialidad-israel-kirzner | Competencia y Empresarialidad | fuente | borrador | 00_inbox/Competencia_y_empresarialidad__Israel_Kirzner.md
- contaminando-las-urnas | Contaminando las urnas | fuente | borrador | 00_inbox/contaminando-las-urnas.md
...
```

### read_document

Returns the document resolved by `id` or by its file name without extension:

```text
read_document("la-etica-de-la-libertad")

---
id: la-etica-de-la-libertad
titulo: LA ÉTICA DE LA LIBERTAD
...
---

# LA ÉTICA DE LA LIBERTAD

<body>
```

### get_document_metadata

Same resolution as `read_document`, but returns only the validated
frontmatter — useful when the agent only needs title, author, tags, concepts
or revision state.

### search_documents

Full-text and field search. The query is matched case- and
accent-insensitively, so `calculo economico` also finds "cálculo económico".
With `campo="texto"` the search covers the title and the body; the other
fields search only that metadata field.

```text
search_documents("cálculo económico", campo="texto")

[competencia-y-empresarialidad-israel-kirzner] Competencia y Empresarialidad
…i crítica, a este respecto, es paralela a la de Hayek en el debate clásico sobre la posibilidad del cálculo económico en el socialismo. Hayek demos- tró16 que los autores que afirmaban esa posibilidad lo hacían, al pa…

[la-etica-de-la-libertad] LA ÉTICA DE LA LIBERTAD
…
```

```text
search_documents("Rothbard", campo="autor")

[el-hombre-la-economia-y-el-estado-volumen-2] El hombre, la economía y el estado, Volumen 2
Murray N. Rothbard

[la-etica-de-la-libertad] LA ÉTICA DE LA LIBERTAD
Murray N. Rothbard
```

### get_glossary

Without arguments, returns every glossary entry. With a term, matches by slug
(so `acción humana`, `accion humana` and `Acción Humana` resolve to the same
entry):

```text
get_glossary("acción humana")

### acción humana
Acciones voluntarias y conscientes realizadas por individuos que influyen en el desarrollo y dirección de una empresa…
```

### get_profile

Resolves the profile by exact slug first, then by comparing the normalised
entity name with the `entidad:` field of each profile. Normalisation ignores
case, accents, middle initials and particles such as "von" or "de", so
`Murray Rothbard` also finds the profile generated for `Murray N. Rothbard`.

```text
get_profile("Murray N. Rothbard")

---
entidad: Murray N. Rothbard
generado: '2026-12-06T23:04:51Z'
obras:
- titulo: El hombre, la economía y el estado, Volumen 2
  origen: metadatos
...
---

# Murray N. Rothbard
...
```

## Error contract

Tools never raise: any failure becomes a plain string beginning with
`Error: `. The most common cases:

| Situation | Returned string |
|-----------|-----------------|
| Unknown document id | `Error: No existe el documento 'no-existe-123'.` |
| Unknown profile | `Error: No existe perfil para 'Persona Inexistente'.` |
| Unknown glossary term | `Error: No existe el término 'xyz' en el glosario.` |
| Glossary not generated yet | `Error: No existe '_meta/glosario.md'. Ejecuta 'oc generate glossary' primero.` |
| Project not initialised | `Error: No se encontraron '00_inbox/' ni '10_docs/'. Ejecuta 'oc init' primero.` |
| Invalid search field | `Error: Campo de búsqueda inválido: 'titulo'. Usa: texto, tags, conceptos, autor.` |

Documents with malformed frontmatter are skipped by `list_documents` and
`search_documents`; they only surface as an error when explicitly requested
by id.

## See also

- [CLI specification](CLI_SPEC.md#oc-mcp-ruta)
- [MCP layer spec](../openspec/specs/mcp-layer/spec.md)
- [Core query spec](../openspec/specs/core-query/spec.md)
