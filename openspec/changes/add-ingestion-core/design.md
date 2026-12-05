# Design: add-ingestion-core

## Context

La spec `core-ingestion` define el contrato de conversión y ensamblado. El cambio
también añade `resumen` a `DocumentoMetadata` (capacidad `documento-schema`) y
declara el backend PDF de MarkItDown.

## Decisions

### D1. `guardar_crudo` es la única función que escribe
`convertir_pdf`, `convertir_url`, `extraer_metadatos` y `ensamblar_documento` son
puras (solo leen sus entradas / red). La persistencia se concentra en
`guardar_crudo(texto_crudo, directorio)`, que escribe `directorio/<hex>.md`
(ficheros **Markdown**, como pidió el usuario), crea el directorio si falta y es
idempotente: si el fichero ya existe con el mismo contenido, no se reescribe. El
hash se calcula con `DocumentoMetadata.calcular_hash` (convención `strip` del repo).

### D2. `convertir_pdf` devuelve el mismo artefacto dos veces
MarkItDown produce un único artefacto Markdown (`DocumentConverterResult.
text_content`). Por tanto `texto_crudo` es el mismo contenido que
`cuerpo_markdown`; el contrato solo exige que ambos sean strings no vacíos.

### D3. `convertir_url` usa `fetch_url` + dos `extract`
`trafilatura.fetch_url(url)` descarga el HTML; luego `extract(..., output_format=
"markdown")` y `extract(..., output_format="txt")`. `fetch_url` devolviendo `None`
o extracción vacía ⇒ `ValueError`; las excepciones del extractor se propagan.
Los tests parchean `fetch_url`/`extract` (este entorno no tiene red).

### D4. JSON del LLM estricto con extras ignorados
`extraer_metadatos` valida `tipo_fuente` con `typing.get_args(TipoFuenteItem)`
antes de llamar al LLM, exige las 4 claves semánticas con sus tipos y devuelve
**solo** esas 4 (extras ignoradas). JSON inválido, claves ausentes o tipos
incorrectos ⇒ `ValueError`.

### D5. `ensamblar_documento` nunca lee campos técnicos del LLM
Solo lee `titulo`, `tags`, `resumen` y `conceptos` de `metadatos_propuestos`.
`id`, `hash_cuerpo` y fechas los calcula el código. Si falta `titulo`, la clave se
omite del dict de construcción para que Pydantic emita "Field required". Las
fechas usan `datetime.now(timezone.utc)`.

### D6. Dependencias
`requirements.txt`: `markitdown` → `markitdown[pdf]` (pdfminer + pdfplumber). Para
mantener compatibilidad con `marker-pdf` se fijó `pdfplumber==0.11.9` y
`pypdfium2==5.10.1`, que satisfacen `pdftext==5.10.1` y `markitdown[pdf]`
(`pdfplumber>=0.11.9`). `pip check` queda limpio.

## Out of Scope

- Implementaciones concretas de `LLMProvider` (Ollama/OpenRouter).
- CLI, scheduler, marker, cableado de `procesamiento`/`generacion`, Wiki validator.
