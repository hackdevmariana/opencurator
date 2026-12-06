## Context

El glosario hace una llamada al LLM por término con el contexto completo
(título, resumen y hasta 2 fragmentos por documento). Con muchas referencias el
prompt crece sin límite y Ollama devuelve 500; además una respuesta vacía o un
timeout se tratan como fallo definitivo. La opción de regenerar todo el glosario
castiga al usuario cuando solo fallan unos pocos términos.

## Goals / Non-Goals

**Goals**
- Acotar el contexto enviado (≤ 2000 caracteres) sin perder la cabecera del
  término.
- Recuperar definiciones vacías/cortas con un contexto mínimo.
- Absorber timeouts y 500 transitorios con un reintento y backoff en el
  provider.
- Regenerar solo los términos fallidos sin gastar llamadas en los válidos.

**Non-Goals**
- Truncar el contexto de `generate profile` (solo se beneficia del reintento
  del provider).
- Reintentos configurables por CLI o por término.
- Cambiar el formato del glosario o el esquema de documentos.
- Paralelizar las llamadas al LLM.

## Decisions

### Truncado: total ≤ 2000 incluyendo el marcador
`truncar_contexto` corta en `2000 - len("\n" + MARCADOR_TRUNCADO)` y añade
`... [contexto truncado]`, de modo que la cadena final nunca supera los 2000
caracteres. Se aplica tanto al contexto completo como al mínimo (los títulos y
resúmenes de 43 documentos también pueden pasarse). El corte se hace una sola
vez, antes de construir el prompt.

### Reintento con contexto mínimo: umbral 20 y una sola vez
Tras `_limpiar_definicion`, una definición con `len < 20` (lo que incluye la
vacía) dispara **un** reintento con `construir_contexto_minimo`, que solo envía
`Título:` y `Resumen:` de cada documento (sin fragmentos del cuerpo). Si el
segundo resultado sigue siendo corto, se usa `PLACEHOLDER` y se registra un
fallo. Nunca hay un tercer intento: el coste queda acotado a 2 llamadas por
término.

### Backoff en el provider, no en el glosario
El reintento ante timeout/5xx vive en `OllamaProvider.generar` porque beneficia
a cualquier consumidor (ingesta, glosario, perfil) y mantiene el contrato
`generar(prompt) -> str`. Reintenta solo `httpx.TimeoutException` y respuestas
con status ≥ 500, con `time.sleep(2)` entre intentos. `ConnectError` y 4xx no se
reintentan (no son transitorios). Tras el segundo fallo se lanza `ValueError`,
igual que hoy, para que la CLI y el glosario lo capturan como un fallo normal.

### --retry-failed: reparsear el Markdown, conservar lo válido
`parsear_glosario` divide por encabezados `### `, calcula la clave con
`slugificar` y recorta la definición antes de `**Referencias:**`, descartando la
línea de variantes y el marcador de documento único (si no, se duplicarían al
re-renderizar). Son pendientes las entradas cuyo valor es el placeholder **o**
que no existen en el archivo (términos nuevos: no son trabajo perdido). El resto
se copia a `entrada.definicion` y se re-renderiza sin llamada. El archivo se
reescribe completo con un timestamp nuevo.

## Risks / Trade-offs

- Truncar a 2000 puede dejar fuera parte del contexto en términos muy
  repartidos; la cabecera (título/resumen) y los primeros fragmentos suelen
  bastar para una definición de 2-3 frases.
- El umbral de 20 caracteres es heurístico: una definición válida muy breve se
  reintentaría (coste de una llamada extra) y una respuesta basura de ≥ 20
  caracteres pasaría. Se acepta por simplicidad y por alinearse con el caso real.
- El reintento de 2 s duplica la latencia de los fallos transitorios; el
  beneficio de evitar placeholders lo compensa.
