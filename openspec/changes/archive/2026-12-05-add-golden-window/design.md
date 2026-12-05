## Context

`extraer_metadatos` envía hoy el texto crudo completo en un único bloque. En
documentos largos (libros, revistas) el modelo da peso a la cola del documento y
confunde el título/autor del catálogo editorial con los reales de la portada. La
ventana de atención de un modelo 7B no necesita el final del libro para resumir
el tema, y el final sí contiene ruido bibliográfico (colecciones, índices,
créditos).

## Goals / Non-Goals

**Goals**
- Título y autor determinados por la portada (primeros 4000 caracteres).
- Resumen y conceptos con una ventana suficiente (15000 caracteres) pero sin la
  cola distractora del documento.
- Instrucción explícita y testeable, sin scripts de limpieza regex frágiles.

**Non-Goals**
- Dos llamadas al LLM (una por ventana): se mantiene una sola llamada con el
  prompt dividido en bloques.
- Detectar heurísticamente páginas de portada/créditos: la instrucción y las
  ventanas bastan.

## Decisions

### Dos ventanas, un solo prompt
`texto_portada = crudo[:4000]` y `texto_cuerpo = crudo[:15000]`. El prompt
presenta la portada y —solo si el texto supera 4000 caracteres— la continuación
`texto_cuerpo[4000:]` en bloques etiquetados. Así el contenido total enviado es
exactamente `crudo[:15000]`, sin duplicar 4000 caracteres en cada petición.

### Texto corto sin duplicación
Si `len(crudo) ≤ 4000`, portada y cuerpo coinciden: se usa un único bloque
`Texto: …` y la instrucción anti-distracción sigue presente (inofensiva).

### Instrucción final, verbatim
La instrucción anti-distracción se añade al final absoluto del prompt, después
de las instrucciones de JSON y de ruido de cabeceras/pies. Nombrar las secciones
prohibidas ("En la misma colección", "Catálogo de la editorial", "Índice",
"Créditos") da al modelo un anclaje concreto que un simple "ignora el final" no
ofrece.

### `autor` ya soportado
El JSON esperado y la validación de `autor` (lista, coerción de string, ausente
→ None) vienen del cambio `add-doc-autor`; este cambio no altera ese contrato.

## Risks / Trade-offs

- Un título/portada que aparezca después del carácter 4000 se perdería: se acepta
  porque en el corpus real (libros y revistas) la portada va al principio, y los
  primeros 4000 caracteres cubren de sobra una cubierta.
- El resumen pierde información de la segunda mitad del documento: se acepta
  (15000 caracteres son suficientes para el tema) y protege de la distracción.
- `core-ingestion` exigía que el prompt incluyera el texto crudo: el delta
  actualiza ese escenario a "ventana de 15000 caracteres".
