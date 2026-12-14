# Design: add-skip-existing-to-generate-profile

## Context
`--force` ya implementa la creación standalone (sin menciones, sin LLM, sin
`config.yaml`) pero sobrescribe el destino existente. El flujo batch necesita
"ensure exists": crear solo lo que falte y no tocar lo curado.

## Decisions

1. **Nombre**: `--skip-existing` con alias `--if-missing` (misma opción Typer,
   como `--force`/`--standalone`).
2. **Orden de comprobaciones**: (a) slug → exit 2 si inválido; (b) init vía
   `_documentos_del_proyecto()` → exit 2 sugiriendo `oc init`; (c)
   `destino.exists()` → si existe, aviso y exit 0; (d) creación standalone.
   Consecuencia deliberada: con `--skip-existing` y perfil existente pero corpus
   ausente manda la precondición → exit 2 (el usuario pidió no relajarla).
3. **Rama unificada**: `if force or skip_existing:` reutiliza la rama standalone
   existente; el check de existencia va al inicio y solo si `skip_existing`.
   Sin helper nuevo, refactor mínimo del bloque actual.
4. **Sin `--force` + skip**: cuando el destino falta, `--skip-existing` implica
   standalone (no busca menciones, no llama al LLM) → operación batch posible
   con ~50 autores sin `config.yaml`. Con menciones presentes también crea el
   esqueleto (mismo criterio que `--force`).
5. **Prioridad sobre `--force`**: con ambos flags y perfil existente → se omite
   (el contrato de skip es "no tocar existentes").
6. **Variantes en existentes**: al omitir no se leen ni se fusionan variantes;
   solo se aplican `--variantes`/`--auto-variantes` al crear. Añadir variantes a
   un perfil existente queda fuera de alcance (backlog: `--add-variantes`).
7. **Mensajes exactos**:
   - Creación: `Perfil: <entidad> · Perfil creado en modo standalone (sin
     documentos ingeridos) · <ruta>` (idéntico a `--force`).
   - Omitido: `Perfil <entidad>: ya existe, omitido.` en amarillo, sin resumen
     de creación; `<entidad>` con `escape()` de Rich.
8. **Exit codes**: 0 si crea u omite; 2 si slug inválido o proyecto sin init.
   No aplica el exit 1 de secciones fallidas (no hay LLM). `--quick` sin efecto
   (como con `--force`).
9. **Spec**: solo `cli-layer` (MODIFIED); nada en `core/` ni `schemas/`. El
   texto del requisito se copia literal de la base e inserta el nuevo párrafo
   tras "...unless `--force` is given." y los 7 escenarios al final del bloque
   (garantiza copia byte a byte de lo existente).
10. **Sin precondiciones de archivado** (verificado arriba).

## Risks / Trade-offs
- Omisión silenciosa en batch: el curador ve el aviso amarillo por perfil y
  exit 0; comportamiento deseado ("no hay nada que hacer" no es error).
- Existencia comprobada tras init: un estado mixto (`_meta/perfiles/` sin
  `00_inbox/`) sale con 2 — coherente con `--force`.
- Duplicación de la rama standalone `force`/`skip` se resuelve unificando el
  bloque, no extrayendo helpers, para minimizar el diff sobre código ya testeado.
