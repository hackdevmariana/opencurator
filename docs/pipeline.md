# Pipeline de curación de OpenCurator

OpenCurator transforma fuentes dispersas (PDFs, URLs, notas) en una base de
conocimiento navegable, consultable por humanos y agentes. Este documento
describe el flujo completo y cuándo usar cada comando.

## Diagrama

```mermaid
graph TD
    A[PDF / URL / TXT] -->|oc ingest| B[00_inbox/]
    B -->|oc normalize| C[Markdown limpio]
    C -->|oc validate| D{¿Válido?}
    D -->|No| E[Corregir frontmatter]
    E --> D
    D -->|Sí| F[Documento válido]
    F -->|oc split --from-index| G[Capítulos cap-01..cap-NN]
    F -->|oc generate glossary| H[Glosario]
    F -->|oc generate profile| I[Perfiles de autores/entidades]
    F -->|oc generate quotes| J[Citas verificables]
    F -->|oc generate criterion| K[Criterios normativos]
    F -->|oc link| L[Enlaces tipados manuales]
    F -->|oc detect-candidates| M[Candidatos programáticos]
    M -->|oc analyze-relations --candidates| N[Propuestas LLM]
    N -->|oc review-relations| L
    F -->|oc verify| O[Vigencia con trazabilidad]
    L -->|oc export obsidian| P[Vault Obsidian]
    O -->|oc check-vigencia| Q[Dashboard de vencidos]
    F -->|oc remove --cascade| R[Borrado seguro]
    P --> S[Agente MCP consulta]
    K --> S
    O --> S
```

## Tabla de comandos

| Fase | Comando | Cuándo usarlo | Salida |
|------|---------|---------------|--------|
| **Ingesta** | `oc ingest <pdf\|url>` | Tienes una fuente nueva | Markdown en `00_inbox/` |
| **Limpieza** | `oc normalize` | Tras ingestar, para quitar numeración de páginas y saltos raros | Markdown limpio in-place |
| **Validación** | `oc validate` | Antes de cualquier otra cosa; detecta frontmatter roto | Informe de errores |
| **División** | `oc split --from-index <indice.txt>` | Documento largo con índice conocido | Carpeta `cap-01.md`..`cap-NN.md` |
| **Curación** | `oc generate glossary` | Extraer términos clave | `_meta/glosario.md` |
| **Curación** | `oc generate profile` | Perfiles de autores/entidades | `_meta/perfiles/<slug>.md` |
| **Curación** | `oc generate quotes` | Citas textuales verificables | `_meta/citas/<tema>.md` |
| **Normativo** | `oc generate criterion --nivel <n>` | Documentar preferencias/decisiones | `00_inbox/<id>.md` con `tipo: criterio` |
| **Grafo manual** | `oc link <a> <b> --tipo <t>` | Conoces una relación explícita | Frontmatter de `<a>` actualizado |
| **Grafo auto** | `oc detect-candidates` | Descubrir pares relacionados | `_meta/candidates.json` |
| **Grafo auto** | `oc analyze-relations --candidates` | Clasificar candidatos con LLM | `propuestas.json` |
| **Grafo auto** | `oc review-relations` | Curar propuestas una a una | Relaciones en frontmatter |
| **Vigencia** | `oc verify <doc> --confianza alto` | Verificar un dato crítico | `vigencia` actualizada |
| **Vigencia** | `oc check-vigencia` | Revisión semanal | Tabla de vencidos |
| **Export** | `oc export obsidian` | Navegar en Obsidian | `_export/obsidian/` |
| **Mantenimiento** | `oc remove --cascade` | Borrar un documento | Archivo + referencias purgadas |
| **Consulta** | `oc search <texto>` | Buscar en títulos, cuerpos y notas | Snippets con contexto |
| **Consulta** | `oc stats` | Vista general del proyecto | Paneles con contadores |
| **Agente** | `oc mcp` | Exponer a agentes vía MCP | Servidor stdio |

## Tipos de documento

| Tipo | Uso | Ejemplo |
|------|-----|---------|
| `fuente` | Documento primario (libro, artículo) | `la-accion-humana.md` |
| `sintesis` | Resumen o compilación | `resumen-austriacos.md` |
| `criterio` | Norma/decisión del curador | `preferir-fuentes-primarias.md` |
| `perfil` | Entidad (autor, herramienta) | `_meta/perfiles/ludwig-von-mises.md` |
| `glosario` | Términos del dominio | `_meta/glosario.md` |

## Tipos de relación

| Tipo | Semántica | Ejemplo |
|------|-----------|---------|
| `apoya` | B refuerza la tesis de A | `etica-libertad` apoya `accion-humana` |
| `refuta` | B contradice a A | `keynes` refuta `hayek` |
| `amplia` | B profundiza en un aspecto de A | `volumen-2` amplía `accion-humana` |
| `cita` | B menciona explícitamente a A | Rothbard cita a Mises |
| `contrasta` | B presenta una perspectiva distinta | `camino-servidumbre` contrasta `economia-para-todos` |
| `influye` | A influyó en la escritura de B | Mises influye en Hayek |
| `depende_de` | B requiere A para entenderse | `cap-03` depende_de `cap-02` |

## Niveles de criterio

| Nivel | Fuerza | Ejemplo |
|-------|--------|---------|
| `preferencia` | Recomendación flexible | "Preferir PostgreSQL" |
| `obligacion` | Regla no negociable | "Secretos fuera del código" |
| `restriccion` | Límite externo | "No servicios sin suscripción" |
| `excepcion` | Caso justificado | "React solo si el proyecto lo exige" |

## Niveles de confianza (vigencia)

| Nivel | Cuándo usarlo |
|-------|---------------|
| `alto` | Verificado en fuente oficial + probado personalmente |
| `medio` | Verificado en fuente oficial |
| `bajo` | Fuente secundaria o testimonio |
| `sin_verificar` | Dato importado sin revisión |

## Principio rector

> **El modelo propone, el código valida, el humano cura.**

Cada comando respeta este principio:

- **Propone**: `oc ingest`, `oc generate`, `oc analyze-relations`, `oc detect-candidates` generan candidatos o artefactos.
- **Valida**: el schema Pydantic, los filtros de confianza, la verificación literal de citas, la detección de duplicados.
- **Cura**: `oc review-relations`, `oc verify`, `oc link`, edición manual en Obsidian.

Ninguna salida de LLM se persiste sin pasar por la capa de validación. Ninguna decisión automática sobrescribe el juicio del curador.
