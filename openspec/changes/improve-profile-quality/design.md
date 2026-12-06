## Context

`core/generation/profile.py` genera tres secciones con tres llamadas
independientes, pero no trunca el contexto, no filtra respuestas en otros
idiomas y no distingue entidades con muy pocas menciones. La spec base también
exige que el Markdown empiece por `# Perfil:`, lo que impide un frontmatter.

## Goals / Non-Goals

**Goals**
- Reutilizar `truncar_contexto` y `_contiene_cjk` del glosario para que ambas
  generaciones compartan el mismo comportamiento.
- Añadir un modo rápido de una sola llamada para contextos pequeños.
- Marcar las obras como generadas por IA en YAML legible por máquina.

**Non-Goals**
- Auto-activar `--quick` (lo decide el usuario con el flag).
- Validar CJK en nombres propios legítimos de obras.
- Migrar perfiles ya escritos al nuevo formato.

## Decisions

### Truncado y CJK reutilizados del glosario
Se importan `LIMITE_CONTEXTO`, `MARCADOR_TRUNCADO`, `truncar_contexto` y
`_contiene_cjk` desde `core.generation.glossary`. El contexto se trunca una vez
y se reutiliza en las llamadas de la invocación. Una sección con CJK (resumen,
cualquier idea o cualquier obra) se trata como fallo de sección, igual que el
glosario.

### Modo rápido de una llamada
`generar_secciones(..., rapido=True)` usa un único prompt que pide un JSON con
`{"resumen", "ideas", "obras"}`. El truncado y el filtro CJK se aplican a cada
sección del resultado. Si la llamada falla, las tres secciones usan el
placeholder y se reporta el fallo.

### Frontmatter YAML de obras
El archivo empieza por:

```yaml
---
entidad: <nombre>
generado: <ISO-8601 UTC>
obras:
  - titulo: <título>
    origen: ia
---
```

Se serializa con `yaml.safe_dump(sort_keys=False, allow_unicode=True)`. Si las
obras no están disponibles (fallo o lista vacía), `obras` es `[]`. El cuerpo
mantiene `# Perfil:`, el timestamp visible, las tres secciones y `Referencias`.

### Prompts solo en español
Los cuatro prompts (tres secciones + rápido) incluyen la instrucción de
responder únicamente en español, coherente con el glosario.

## Risks / Trade-offs

- El frontmatter duplica `entidad`/`generado` respecto al cuerpo visible; es el
  coste de tener metadatos legibles por máquina.
- El modo rápido ahorra dos llamadas pero pierde la especialización por sección;
  está pensado para 1-2 menciones.
- El rechazo CJK descarta obras con títulos en otros alfabetos; aceptado por
  coherencia con el glosario.
