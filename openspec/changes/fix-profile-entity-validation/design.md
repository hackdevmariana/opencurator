## Context

`generate_profile` calcula `slug = DocumentoMetadata.generar_id(nombre_entidad)`
justo antes de escribir y usa directamente `f"{slug}.md"`. Para entradas como
`.` o `...` el slug queda vacío, lo que produce `_meta/perfiles/.md`.

## Goals / Non-Goals

**Goals**
- Rechazar nombres de entidad cuyo slug sea inválido antes de leer el proyecto,
  llamar al LLM o crear archivos.
- Mantener el comportamiento actual para entidades válidas.

**Non-Goals**
- Cambiar `DocumentoMetadata.generar_id`.
- Añadir validación equivalente en core o MCP (solo CLI).
- Actualizar docs.

## Decisions

### Validación al inicio del comando
Al comienzo de `generate_profile` se calcula el slug y se valida:

```python
slug = DocumentoMetadata.generar_id(nombre_entidad)
if not slug or not any(caracter.isalnum() for caracter in slug):
    raise ValueError(f"Nombre de entidad no válido: '{nombre_entidad}'.")
```

`_manejar_errores` captura `ValueError`, imprime `Error: ...` en rojo y sale con
código 2. No se ejecuta `_documentos_del_proyecto()`, no se carga config, no se
crea el LLM y no se crea `_meta/perfiles/`.

### Criterio de validez
Slug vacío o sin ningún carácter alfanumérico (Unicode). El slug solo contiene
`[a-z0-9-]` por `generar_id`, pero el criterio pedido se aplica explícitamente.

### Mensaje fijo
`Nombre de entidad no válido: '<nombre_entidad>'.`

## Risks / Trade-offs

- La validación ocurre antes de la comprobación de proyecto: una entidad
  inválida falla con exit 2 incluso fuera de un proyecto. Es el comportamiento
  más seguro para cumplir “antes de tocar el sistema de archivos”.
