## Why

Ni `oc rename` (normaliza nombres de PDF) ni `oc deduplicate` (elimina cuerpos
idénticos) resuelven el caso real: revisar a mano si el nombre de cada `.md` en
`00_inbox/` y `10_docs/` describe su contenido. Hacerlo a ciegas obliga a abrir
cada archivo por separado y renombrarlo sin ver el título ni el cuerpo.

## What Changes

- Nuevo comando `oc checknames` que recorre los `.md` del proyecto y, para cada
  uno, muestra su nombre, el cuerpo sin frontmatter (primeras líneas según el
  alto del terminal) y un menú de 5 opciones: mantener, cambiar completamente,
  modificar el actual, saltar o salir.
- Validación de nombres al cambiar/modificar: no vacío, sin
  `()[]{}\/#?*:'"<>|`, sin terminar en espacio o guion bajo; si el destino
  existe se pregunta si sobrescribir y, si se rechaza, se vuelve a pedir.
- Opciones `--dry-run`, `--directory <ruta>` y `--limit <n>`.
- Resumen final con archivos revisados, mantenidos, cambiados, modificados y
  saltados.
- Con stdin no interactivo no se puede mostrar el menú: error rojo y exit 2.

## Capabilities

### New Capabilities
- Ninguna.

### Modified Capabilities
- `cli-layer`: nuevo comando `checknames` de revisión y renombrado asistido.

## Impact

- Modificados: `cli/main.py`, `tests/cli/test_checknames.py` (nuevo).
- Sin cambios de esquema ni dependencias: reutiliza `rich.panel.Panel`,
  `rich.prompt.Prompt`, `_es_interactivo`, `_documentos_del_proyecto` y
  `CARACTERES_PELIGROSOS` de `cli/rename.py`.
- No toca `oc rename` ni `oc deduplicate`.
