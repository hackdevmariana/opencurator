## Why

En libros y revistas largos el LLM atiende al final del texto: en una prueba con
un libro de 590 páginas tomó el título y el autor de la página "EN LA MISMA
COLECCIÓN" (Murray N. Rothbard) en lugar de la portada real (Ludwig von Mises).
Pasar el texto completo en un solo bloque satura la atención del modelo y hace
la extracción dependiente de la cola del documento.

## What Changes

- Estrategia "Ventana Dorada" en `extraer_metadatos`: se construyen dos ventanas
  del texto crudo — portada (`crudo[:4000]`, fuente del título y del autor) y
  cuerpo (`crudo[:15000]`, suficiente para resumen y conceptos).
- El prompt presenta el texto en dos bloques etiquetados (portada y
  continuación, sin duplicar contenido) cuando el documento supera los 4000
  caracteres; con textos cortos usa un único bloque.
- Instrucción anti-distracción al final del prompt: el TÍTULO y el AUTOR están
  al principio; ignorar secciones finales ("En la misma colección", "Catálogo
  de la editorial", "Índice", "Créditos") para determinarlos; usar el resto solo
  para el resumen y los conceptos.
- El campo `autor` (ya existente) sigue formando parte del JSON esperado y de la
  validación.

## Capabilities

### New Capabilities
- Ninguna (amplía `core-ingestion`).

### Modified Capabilities
- `core-ingestion`: el prompt de `extraer_metadatos` contiene ahora una ventana
  del texto (15000 caracteres en dos bloques etiquetados) en lugar del texto
  crudo completo, más la instrucción anti-distracción.

## Impact

- Modificados: `core/ingestion/metadata.py` (ventanas + prompt),
  `tests/core/ingestion/test_metadatos.py`.
- Sin cambios en la firma pública de `extraer_metadatos`: la CLI y el resto del
  pipeline no se tocan.
- Sin nuevas dependencias.
