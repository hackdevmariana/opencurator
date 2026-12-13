# Design: add-dedup-command

## Context
`oc deduplicate` detecta duplicados exactos por `hash_cuerpo` en los
documentos Markdown del proyecto. No cubre PDFs sueltos en un directorio ni
similitud difusa. `oc dedup` añade esa detección usando el texto extraído por
`core/ingestion/converters.py` (`convertir_pdf`), que es de solo lectura.

`AGENTS.md` exige CLI delgada (cero lógica de negocio) y lógica pura en
`core/`. Por eso el algoritmo vive en `core/ingestion/dedup.py` y el CLI solo
renderiza la tabla y ejecuta los borrados.

## Decisions

1. **Algoritmo de similitud**: `difflib.SequenceMatcher(None, a, b,
   autojunk=False).ratio()` sobre el texto extraído de cada PDF. Umbral por
   defecto **85%**; `--threshold` en porcentaje, rango válido (0, 100].
2. **Dry-run por defecto**: muestra la tabla de grupos y no borra nada.
3. **`--delete`**: borra los duplicados de cada grupo conservando un único
   archivo según la regla de conservación (decisión 7).
4. **Optimización por hash**: se calcula SHA-256 de cada PDF. Los archivos
   idénticos byte a byte forman grupos al 100% **sin extraer texto**; solo los
   hashes distintos pasan por `convertir_pdf` + `SequenceMatcher`. Evita
   extraer el mismo contenido varias veces y acelera directorios grandes.
5. **Salida**: tabla Rich con columnas `Grupo`, `Archivo 1`, `Archivo 2`,
   `Similitud` y `Acción recomendada`. Cada fila es un par; un grupo puede
   ocupar varias filas cuando hay más de dos archivos similares.
6. **Agrupación determinista**: glob de `*.pdf` ordenado; pares evaluados en
   orden estable; los pares con similitud ≥ umbral se unen en componentes
   conexas. El número de grupo sigue el orden del primer archivo del grupo.
7. **Regla de conservación** (`elegir_conservado`): si exactamente un archivo
   del grupo tiene `__` en el stem (convención `Autor__Titulo.pdf`) se conserva
   ese; si ambos o ninguno la tienen se conserva el primero alfabéticamente.
   Ejemplo del pedido: `Anarquia_Cotidiana.pdf` se conserva frente a
   `PracticalAnarchy.pdf`.
8. **PDF ilegible** (corrupto, escaneado sin texto, límite excedido): aviso
   amarillo `⚠️ No se pudo leer <nombre> (archivo omitido).`, se excluye de la
   comparación y el resto continúa. `detectar_duplicados` devuelve los nombres
   omitidos. No hay cuarentena: `dedup` no es `ingest`.
9. **Validación y exit codes**: directorio inexistente o que no es directorio
   → rojo exit 2; `--threshold` fuera de (0, 100] → rojo exit 2; directorio sin
   `*.pdf` → amarillo exit 0; sin duplicados → amarillo exit 0; dry-run con
   duplicados → exit 1 (consistente con `deduplicate --dry-run`); `--delete`
   correcto → resumen `Eliminados: N archivos · Conservados: M archivos`, exit
   0. No requiere proyecto inicializado ni `config.yaml`.
10. **`autojunk=False`**: el heurístico `autojunk` por defecto descarta
    elementos muy frecuentes y distorsiona textos largos de libros. Se compara
    el texto completo; trade-off documentado: el coste es cuadrático en el peor
    caso, mitigado por el pre-paso de hash y por directorios de tamaño
    razonable.
11. **`--delete` sin prompt**: el pedido indica borrado automático. El resumen
    final deja traza de lo eliminado y conservado.
12. **CLI delgada**: `core/ingestion/dedup.py` expone
    `detectar_duplicados(directorio, umbral)` (I/O de solo lectura, mismo
    estilo que `convertir_pdf`) y `elegir_conservado(grupo)` (pura). El CLI
    construye la tabla, imprime los avisos y llama a `Path.unlink()` en
    `--delete`. `core/ingestion/converters.py` no se modifica.

## Risks / Trade-offs
- Coste O(n²) de pares tras el pre-paso de hash; aceptable para directorios de
  descargas. Si un directorio fuera enorme, el hash reduce drásticamente las
  extracciones, pero no los pares.
- Comparar el texto completo es más exacto que truncar, a costa de tiempo en
  libros muy largos.
- `--delete` es destructivo y no pide confirmación (decisión 11); la prueba
  previa en dry-run es el mecanismo de seguridad.
- Similitud textual puede agrupar ediciones distintas del mismo libro, no solo
  copias; el umbral del 85% y la acción recomendada lo hacen visible antes de
  borrar.
