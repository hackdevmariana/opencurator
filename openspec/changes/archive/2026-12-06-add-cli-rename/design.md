## Context

`oc ingest` consume archivos del inbox; los nombres con paréntesis, corchetes,
barras o espacios generan rutas incómodas y ruido en el flujo. `slugificar`
(`schemas/documento.py`) no sirve aquí: elimina tildes y pasa a minúsculas,
mientras que este comando debe preservar ambas porque el usuario decide.

## Goals / Non-Goals

**Goals**
- Limpiar nombres de archivo de forma determinista y explicable (3 pasos).
- Operar sobre un archivo, un directorio (solo PDF) o un directorio completo
  (`--all`, todo salvo YAML y dotfiles) con vista previa y confirmación.
- Garantizar que nunca se pierde un archivo: sin sobrescrituras y con sufijos
  numéricos ante colisiones.

**Non-Goals**
- Recursión en subdirectorios: solo los hijos directos de la ruta indicada.
- Cambiar contenido, extensión o codificación de los archivos.
- Renombrar YAML (el usuario debe hacerlo manualmente antes de ingerir).

## Decisions

### Módulo propio `cli/rename.py`
La lógica pura (`normalizar_nombre`, `planificar`) vive en `cli/rename.py`, sin
dependencias de Rich/Typer, para poder testearla directamente. `cli/main.py`
solo registra el comando, pinta la tabla y pide confirmación.

### Normalización en 3 pasos sobre el stem
Se separa con `os.path.splitext`, se limpia el *stem* y se reengancha la
extensión intacta:
1. `re.sub(r'[\(\)\[\]\{\}/\\#?*:\'"<>|]', '', stem)`
2. `stem.replace(' ', '_')`
3. `stem.strip('_-')` (elimina todos los `_`/`-` de los extremos en una pasada;
   si el stem queda vacío, el archivo se omite como no renombrable).
No se normaliza Unicode ni se colapsan espacios: `archivo  nombre.pdf` →
`archivo__nombre.pdf`.

### Sufijo numérico ante colisión
Nunca se sobrescribe un archivo: en POSIX `os.rename` pisa el destino en
silencio, así que el plan comprueba el destino antes de aplicar. Si el nombre
limpiado ya está reclamado por otro archivo del plan, o existe en disco y no es
una fuente que se mueve, se prueba `{stem}-1{ext}`, `{stem}-2{ext}`, …
El siguiente índice se calcula con `glob(f"{stem}-*{ext}")` + regex de dígitos
(máximo existente + 1). Los archivos que no cambian de nombre cuentan como
ocupados (protegen su nombre).

### Orden de aplicación y ciclos
Se aplican los renombres en orden alfabético. Si el destino pertenece a otra
fuente pendiente del lote, se mueve primero esa; ante un intercambio directo se
usa un nombre temporal oculto (`.oc_rename_tmp_*`) solo durante la aplicación.

### Confirmación y salida
Se muestra tabla Rich con columnas `Antes`/`Después` (solo los archivos que
cambian) y resumen `Renombrados: N · Sin cambios: M`. Sin `--yes` se pide
`typer.confirm` (default No). `--dry-run` muestra la tabla sin pedir confirmación
ni tocar el disco.

### Códigos de salida
0 para éxito, `--dry-run` o confirmación rechazada; 2 para ruta inexistente,
YAML individual o error de ejecución (consistente con el requisito existente de
exit codes). No se introduce un código 1 para este comando.

## Risks / Trade-offs

- Un nombre con `-1` legítimo puede recibir `-2` si colisiona: se acepta, el
  objetivo es la unicidad y jamás sobrescribir.
- Los dotfiles se excluyen siempre, incluso con `--all`: evita tocar `.gitignore`,
  `.env` o temporales; renombrarlos es responsabilidad del usuario.
- Un temporizador de aplicación interrumpido puede dejar un `.oc_rename_tmp_*`
  oculto; es un caso extremo y el archivo no se pierde.
