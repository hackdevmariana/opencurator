## Context

Los documentos en `00_inbox/` y `10_docs/` almacenan `conceptos` en frontmatter
(slugificados por el pipeline). `oc generate glossary` es hoy un stub que no
escribe nada; la lógica de generación debe vivir en `core/` (mandato de
`cli-layer`). El glosario es una capa de presentación para humanos.

## Goals / Non-Goals

**Goals**
- Un glosario Markdown único en `_meta/glosario.md`, regenerable, con definición
  por término y referencias a los documentos fuente.
- Agrupación determinista de variantes y presentación legible (forma más
  frecuente) sin romper el orden alfabético.
- Transparencia sobre cobertura: marcar los términos con una sola referencia.

**Non-Goals**
- Perfiles de entidad (`generate profile` sigue siendo stub).
- Indexación vectorial o embeddings.
- Fusión semántica de términos no equivalentes ("estado" ≠ "estado de derecho").

## Decisions

### Agrupación por clave slug, presentación por forma más frecuente
La clave es `slugificar(concepto)` (case/acento-insensible: "Socialismo" y
"socialismo" se agrupan). El encabezado muestra la **forma original más
frecuente** entre los documentos; en empate gana la forma con mayúscula inicial
(y desempate final alfabético determinista). Si hay más de una forma distinta,
se añade una línea `*(también aparece como: …)*` con las otras variantes
ordenadas. Así el glosario es humano y se mantiene la agrupación correcta.

### Marcador de cobertura para un solo documento
Los términos que aparecen en menos de 2 documentos se incluyen igual (orden
alfabético intacto) con el marcador `*(concepto en un solo documento)*` bajo el
encabezado. Los términos con 2+ documentos no llevan marcador.

### Una llamada al LLM por concepto
Cada término se define con una llamada `llm.generar()` en orden alfabético. Es
simple, literal al requisito y aísla fallos por término. Un fallo produce
`_(definición no disponible)_` y no aborta la generación; el comando reporta el
conteo de fallos y sale con código 1.

### Contexto y matching
Para cada término se construyen contexto con título, resumen y hasta 2 frases de
cada documento que lo declara, recortadas (~300 chars). El matching de frases
usa `slugificar(frase)` para encontrar la clave slug (funciona aunque la forma
en el cuerpo tenga acentos/espacios distintos al frontmatter).

### Formato y ubicación
`_meta/glosario.md` (sobrescrito), con `# Glosario`, `Generado automáticamente
el <ISO-8601 UTC>`, `## Términos`, `### <término>`, definición, marcador
opcional, y `**Referencias:**` con enlaces relativos desde `_meta/`
(`../00_inbox/<fichero>.md`, `../10_docs/<fichero>.md`) y el título del
documento como texto (truncado a 60 caracteres con `…`).

### CLI y códigos de salida
`cli/main.py` orquesta: carga/parseo de docs (frontmatter inválido → aviso
amarillo y se omite), progreso con `rich.progress`, escritura y resumen
`Glosario: N términos · M documentos · _meta/glosario.md`. Códigos: 0 éxito, 1
si hubo definiciones fallidas (el glosario se escribe igual), 2 sin proyecto o
error de ejecución/config.

## Risks / Trade-offs

- Una llamada por concepto es más lenta que un lote con 50 PDFs (~30 términos):
  el progreso Rich lo hace tolerable y el aislamiento de fallos lo compensa.
- La "forma más frecuente" depende del corpus actual; al regenerar, el encabezado
  puede cambiar si cambia la distribución (el contenido no).
- Las frases se extraen por heurística de puntuación/slug: suficiente para
  contexto, no perfecta.
