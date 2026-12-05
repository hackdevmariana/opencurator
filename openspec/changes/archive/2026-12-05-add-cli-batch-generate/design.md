## Context

La CLI ya ingiere una fuente por invocación y termina con un panel de resumen.
El flujo de curación real trabaja con lotes (directorios de PDFs, listas de
URLs) y necesita puntos de entrada para artefactos derivados. La CLI debe seguir
siendo delgada: solo I/O y salida de consola; la lógica pesada vive en `core/`.

## Goals / Non-Goals

**Goals**
- Ingesta por lote para PDF (directorio) y URL (archivo `.txt`).
- Tabla de resultados por lote con estado individual y códigos de salida
  coherentes con `validate`.
- Sub-app `generate` con `glossary` y `profile` listos para conectar a
  `core.generation`.
- Salida limpia: sin `DependencyWarning` de urllib3.

**Non-Goals**
- Implementar la generación real de glosario/perfiles (solo stubs).
- Cambiar el output del modo archivo único (los tests existentes lo fijan).
- Descubrimiento recursivo de PDFs (`rglob`); el alcance es `glob("*.pdf")`.

## Decisions

### Detección de modo por tipo de ruta
`ingest pdf`: `Path(ruta).is_dir()` → lote; si no, flujo actual intacto (incluye
el error de archivo inexistente). `ingest url`: si no empieza por `http(s)://` y
termina en `.txt` → lote; en cualquier otro caso, flujo actual. Un directorio
pasado a `ingest url` produce un `ValueError` que explica que se use un `.txt`.

### Un único `_procesar_pdf` y salida intacta en modo único
Se extrae `_procesar_pdf(archivo, config, llm)` del cuerpo actual. El modo único
conserva `_mostrar_resumen` (panel) para no romper los 16 tests de CLI; el modo
lote usa una tabla `Archivo/ID/Título/Estado` y una línea de totales.

### Progreso con `rich.print`, no `rich.progress`
`Progress`/`Live` se comporta distinto en terminal no interactivo y ensucia las
aserciones de `CliRunner`. Un `rich.print` por archivo ("• Procesando …") da
progreso legible y salida estable en tests.

### Fallos por archivo no abortan el lote
En modo lote se captura `Exception` por archivo, se registra el motivo en la
fila y se continúa; el comando termina con exit 1 si hubo algún fallo y 0 si
todo fue bien. Los errores de proyecto/configuración (antes del bucle) siguen
pasando por `_manejar_errores` → exit 2. Se carga config y LLM una sola vez.

### `generate` como Typer anidado con stubs
`generate_app = typer.Typer(...)`; `app.add_typer(generate_app, name="generate")`.
`glossary` valida que exista `00_inbox/` o `10_docs/`, cuenta los `*.md` y
describe el artefacto futuro. `profile <nombre_entidad>` calcula el slug con
`DocumentoMetadata.generar_id` y describe el perfil futuro. Sin proyecto → error
accionable con hint de `oc init` (exit 2).

### Adiós al `DependencyWarning` de urllib3
El warning se dispara al importar `trafilatura.downloads` /
`requests.adapters` (import de `urllib3.contrib.socks` sin PySocks). Se filtra
`warnings.filterwarnings("ignore", category=DependencyWarning)` en `cli/main.py`
**antes** de importar `core.ingestion`, de modo que cubra toda la cadena. Un
test en subproceso (`python -W default -c "import cli.main"`) lo verifica de
forma que fallaría si el filtro desapareciera.

## Risks / Trade-offs

- Capturar `Exception` por archivo puede ocultar errores de programación; se
  acepta porque el modo lote es operativo y debe continuar, y el mensaje queda
  visible en la fila de error.
- El test del warning usa un subproceso (≈0,5 s) porque en proceso el warning ya
  se habría emitido una sola vez y el test no detectaría la regresión.
- Los stubs de `generate` pueden dar la impresión de funcionalidad completa:
  el mensaje dice "Próximamente" y no escribe archivos.
