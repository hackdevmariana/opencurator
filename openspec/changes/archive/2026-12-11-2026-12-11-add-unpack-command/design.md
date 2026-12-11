# Design: add-unpack-command

## Context
`oc unpack` es el primer comando del CLI dedicado exclusivamente a utilidades
de archivos: no hay lógica de dominio, solo I/O mecánico sobre ZIP. El
requisito base de exit codes ya cubre "0 = éxito, 0 = nada que hacer, 2 =
error de ejecución", así que el change solo añade un requisito ADDED en
`cli-layer`.

## Goals / Non-Goals

**Goals:**
- Extraer todos los ZIP de un directorio en el mismo sitio, de forma
  determinista y sin pisar archivos existentes.
- Cero fricción: sin LLM, sin config.yaml, sin proyecto inicializado.

**Non-Goals:**
- Recursividad, borrado de los ZIP tras extraer, contraseñas, otros formatos
  (tar/gz), extracción a un directorio distinto (`--output`).

## Decisions

1. **Implementación en `cli/main.py`** (mandato del usuario): es I/O
   estructural sin conocimiento de dominio, con precedente en `oc init`
   (que crea carpetas en la CLI). No se toca `core/`.
2. **Búsqueda de ZIP**: `iterdir()` filtrando `is_file() and
   suffix.lower() == ".zip"` — el glob `*.zip` es case-sensitive en Linux y
   el mandato pide case-insensitive. Orden: nombres ordenados
   (determinismo).
3. **Sin sobrescritura**: extracción miembro a miembro (no `extractall`
   ciego): directorios con `mkdir(parents=True, exist_ok=True)`; para
   archivos, si el destino ya existe se omite el miembro y se continúa.
4. **`N` del mensaje de éxito** = número de ZIP procesados (aunque todos sus
   miembros ya existieran, el ZIP cuenta).
5. **Zip-slip**: antes de escribir cada miembro se resuelve su ruta contra
   el directorio destino y cualquier ruta que escape (`../...`) aborta con
   error rojo (exit 2). Seguridad sobre extracción de archivos no confiables
   — vetoable.
6. **Archivo corrupto o cifrado** (`BadZipFile`/`RuntimeError`): se
   convierte en `ValueError` → `_manejar_errores` → rojo `Error: ...` exit 2,
   fallando en seco en el primer ZIP ilegible (los `OSError` de permisos ya
   los cubre `_manejar_errores`) — vetoable (alternativa: continuar y
   avisar).
7. **Mensajes exactos**: amarillo `No se encontraron archivos ZIP` (sin
   prefijo `Aviso:`, igual que `No se encontraron candidatos`); verde
   `✓ N archivos ZIP descomprimidos en <directorio>` con `<directorio>`
   tal cual se dio (default `.`); rojo para directorio inexistente/no
   directorio.
8. **Sin proyecto**: a diferencia de casi todos los comandos, `unpack` no
   llama a `rutas_documentos` ni exige `00_inbox/`/`10_docs/`.
9. **Miembros ya extraídos**: se omiten sin aviso (el éxito sigue siendo
   exit 0); no hay opción de forzar sobrescritura.

## Risks / Trade-offs

- **Sin sobrescritura silenciosa** → un ZIP actualizado no refresca archivos
  viejos; el usuario debe borrarlos a mano (decisión del mandato: nunca
  pisar).
- **Fail-fast ante ZIP corrupto** → un directorio con un ZIP rojo impide
  extraer el resto (alternativa vetable: procesar todos y reportar al final).
- **Extracción en el directorio actual del proyecto** podría soltar archivos
  dentro del árbol del proyecto; fuera de alcance (el comando solo extrae,
  nunca reescribe documentos existentes).
