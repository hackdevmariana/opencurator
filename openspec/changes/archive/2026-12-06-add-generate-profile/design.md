## Context

`generate profile` es hoy un stub que solo imprime el slug. Los documentos ya
guardan señales estructuradas de entidades (`autor`, `tags`, `conceptos`,
`fuentes`) y menciones libres en el cuerpo. Falta consolidarlas en una ficha
legible. La lógica debe vivir en `core/` (mandato de `cli-layer`), como en
`generate glossary`.

## Goals / Non-Goals

**Goals**
- Encontrar menciones de una entidad en metadatos y cuerpo con matching
  robusto (mayúsculas, tildes y frontera de palabra).
- Generar un perfil Markdown con resumen, ideas clave, obras mencionadas y
  referencias cruzadas relativas y ordenadas por relevancia.
- Fallar con claridad cuando la entidad no existe en la base (exit 2).

**Non-Goals**
- Resolución de alias o desambiguación de homónimos (p. ej. "Smith" genérico).
- Búsqueda semántica/embeddings: el matching es textual normalizado.
- Actualizar el perfil automáticamente al ingerir (se regenera a demanda).

## Decisions

### Búsqueda por normalización + frontera de palabra
La entidad y el texto se normalizan (NFD sin marcas diacríticas + minúsculas) y
se busca con `(?<!\w)…(?!\w)` para evitar falsos positivos ("Luis" no casa con
"Luisa"). Se consultan `titulo`, `autor`, `tags`, `conceptos`, `resumen`,
`fuentes[].titulo`/`autor` y el cuerpo. Las menciones se agrupan por documento
con conteo y hasta 2 fragmentos de ~300 caracteres, igual que en el glosario.

### Tres llamadas al LLM, una por sección
Resumen, Ideas clave y Obras mencionadas se piden por separado, cada una con un
objeto JSON de una sola clave (`{"resumen": …}`, `{"ideas": […]}`,
`{"obras": […]}`). El `OllamaProvider` fuerza `format: "json"` en todas las
llamadas, así que pedir texto plano provocaba respuestas vacías (`{}`): los
prompts abrazan la gramática JSON y el parser acepta además texto plano como
fallback. Aísla fallos: una sección rota no invalida las demás y produce
`_(no disponible)_` + exit 1. Una lista de obras vacía es un resultado válido
(`_(ninguna mencionada en la base de conocimiento)_`), no un fallo. Las obras
salen del contexto de menciones (citas inline incluidas), no de los metadatos.

### Ordenación de referencias
Por número de menciones descendente y, a igualdad, por título. El enlace usa el
título del documento como texto (truncado a 60 caracteres con `…`) y la ruta
relativa desde `_meta/perfiles/` (`../../00_inbox/<file>.md`).

### Entidad ausente
`buscar_menciones` devuelve una lista vacía (no lanza). La CLI traduce eso a un
error rojo accionable («revisa la ortografía o ingiere más documentos») y exit
2, sin escribir artefacto.

## Risks / Trade-offs

- Matching textual: alias y variantes léxicas ("Mises" vs "Ludwig von Mises")
  requieren que el nombre buscado aparezca tal cual (normalizado). Se acepta;
  la desambiguación queda fuera de alcance.
- Tres llamadas cuestan más latencia que una; el aislamiento de fallos y la
  calidad por sección lo compensan.
- Un "obras" alucinado por el modelo es posible; el prompt lo limita al
  contexto y el usuario revisa el artefacto.
