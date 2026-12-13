# Design: fix-ingest-batch-and-quarantine

## Context
`ingest pdf` acepta hoy un único argumento `ruta: str`. Cuando es un
directorio se expande a `*.pdf` ordenados, se procesa con `_ejecutar_lote`
(tabla final, exit 1 si algo falla) y un fallo no aborta el resto. El ID del
documento lo fija `ensamblar_documento` a partir del título propuesto por el
LLM (`generar_id(titulo)`); el `fuente.id` derivado del stem solo vive dentro
de `fuentes`. `sugerir_id_desde_nombre` normaliza `Autor__Titulo` a
`autor__titulo`, conservando el separador `__` entre autor y título.

## Decisions

1. **Argumento**: `rutas: list[Path] = typer.Argument(...)`. Cada directorio
   se expande a sus `*.pdf` ordenados; cada archivo se procesa tal cual. Orden
   determinista: se respeta el orden de las rutas dadas y cada directorio se
   expande alfabéticamente.
2. **Modos**: un solo argumento que es archivo → modo archivo único (panel
   resumen, comportamiento actual; fallo → rojo exit 2). Cualquier otro caso
   (varios argumentos, o un directorio) → modo lote.
3. **Lote**: iteración con `_ejecutar_lote` ampliado con un hook opcional
   `al_fallar(valor, exc)`; `ingest url` lo deja en `None`. En `ingest pdf` el
   hook imprime `⚠️ Falló {ruta.name}: {mensaje}` en amarillo y mueve el
   original a `raw/failed/{ruta.name}` (creando el directorio). Al final, si
   hubo cuarentenas: `N archivos movidos a raw/failed/ para revisión manual.`
   en amarillo. Exit 1 si algún archivo falló, 0 si todo OK (lógica ya
   existente en `_ejecutar_lote`).
4. **Cuarentena**: solo en modo lote y solo si el fichero existe; una ruta
   inexistente dentro de un lote múltiple produce fila de error y aviso, sin
   movimiento posible. Se usa `shutil.move`; si el destino ya existe se añade
   sufijo numérico (`informe-1.pdf`) para no perder archivos ya cuarentenados.
5. **ID semántico**: `sugerir_id_desde_nombre(ruta)` en `core/ingestion/naming.py`
   (función pura, sin I/O): si `"__" in ruta.stem` parte el stem por el ÚLTIMO
   `__` (autor + título), normaliza cada parte (minúsculas, sin tildes,
   puntuación fuera, espacios y `_` a `-`) y las reúne con `__` conservado
   (`Autor__Titulo.pdf` → `autor__titulo`, `Joseph__Alois__Schumpeter__Titulo.pdf`
   → `joseph-alois-schumpeter__titulo`); `None` si no hay `__` o alguna parte
   queda vacía.
6. **Integración**: en `_procesar_pdf`, tras `ensamblar_documento`, si el id
   sugerido existe se aplica con `doc.model_copy(update={"id": sugerido})`; el
   título propuesto sigue siendo el campo `titulo`, pero el `id` prioriza el
   stem. Mantiene `ensamblar_documento` intacto y el delta de
   `core-ingestion` como solo-ADDED.
7. **Invariante**: la función es pura y agnóstica de CLI; `converters.py` no se
   toca.

## Risks / Trade-offs
- Un PDF fuera del proyecto que falle se mueve al `raw/failed/` del proyecto
  actual (cwd), como pide la spec; el aviso incluye el nombre del archivo.
- `--force`/otros flujos no se ven afectados: el cambio de id solo aplica a
  stems con `__`.
- El modo lote mantiene la tabla y el exit 1 existentes; solo añade aviso,
  movimiento y resumen.
