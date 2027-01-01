# Design: `fix-verify-vigencia-paths`

## Context

- `oc verify` tiene modo dual: posicional sin flags externos = vigencia (core
  determinista, sin LLM); sin posicional o con flags externos = verificación
  externa. Esta spec toca **solo** la rama vigencia.
- `core/query.py::_resolver_documento` (`:367`) resuelve por `id` exacto o
  `stem` iterando `rutas_documentos()` (`00_inbox/*.md`, `10_docs/*.md`, no
  recursivo). Si no encuentra: `FileNotFoundError(f"No existe el documento '{id_o_nombre}'.")`.
- `actualizar_vigencia` (`:412`) valida confianza/verificador antes de resolver,
  luego llama `_resolver_documento`, actualiza `vigencia` y reescribe frontmatter
  preservando el cuerpo byte a byte. Tiene 10 hermanos llamadores en
  `core/query.py` (leer_metadatos, añadir_nota, añadir_relacion, mover, ...).
- `DocumentoMetadata` (`schemas/documento.py`) es `extra="forbid"` y requiere
  `id/titulo/tipo/fecha_creacion/fecha_modificacion/fuentes(min1)`. `PerfilDraft`
  (`schemas/perfil.py`) es `extra="forbid"`. `core/verification.py` revalida
  drafts con `PerfilDraft.model_validate` al aplicar → escribir `vigencia:` en
  un draft lo rompería.
- Bug reportado: `oc verify $(pwd)/_meta/queue_drafts/jesus-huerta-de-soto.md`
  y `oc verify _meta/perfiles/friedrich-hayek.md` → `Error: No existe el documento
  '<ruta>'` aunque el archivo existe. El modo externo (`--entity`) sí localiza
  la entidad.

## Goals / Non-goals

**Goals**
- Distinguir los 3 estados definidos por el usuario: (1) no existe/no match →
  error actual; (2) ruta existente + documento válido → vigencia; (3) ruta
  existente + no documento válido → error honesto + hint accionable.
- Reutilizar la regla de resolución de vigencia existente (directorios
  gestionados + contrato de documento), sin tercera definición.
- No escribir `vigencia:` en drafts/perfiles; no redirigir al modo externo.
- Mantener core sin Rich/Typer y sin dependencias nuevas; determinismo.

**Non-goals**
- Modo externo, `--entity`, `--quiet`/progreso, prompts, schemas, mcp_server,
  cache/rate-limit/matching.
- Rutas en otros comandos `id_o_nombre`.
- `--auto-retype`.

## Decisions

### D1 — Alcance: solo `oc verify` (OBLIGATORIO, registrar)
La resolución por ruta se limita a `oc verify`. Razón: `verify` es el único
comando con semántica dual (posicional = documento de vigencia **o** entidad
externa); la ambigüedad que produjo el bug solo existe aquí. El resto de
comandos tienen un único modo (documento por id/stem), así que extender rutas
al resolvedor compartido sería scope creep sobre 11 call sites.

`_resolver_documento` **NO** cambia su firma ni su contrato. La resolución
path-aware vive en la rama vigencia: o bien `actualizar_vigencia` acepta una
ruta de archivo reconocida directamente, o se extrae un helper interno de
vigencia (p. ej. `_resolver_documento_vigencia`) usado solo por
`actualizar_vigencia`/CLI de verify. La elección de forma queda a la
implementación siempre que se respete este límite.

**Candidato futuro (NO implementar ahora):** `add-path-resolution-all-commands`,
solo si aparece necesidad real. Esta nota evita que alguien "arregle la
inconsistencia" tocando `_resolver_documento` sin spec.

### D2 — Candidatura de ruta (resuelve OQ1: shadowing de ID)
Un argumento `arg` es **candidato de ruta** iff:
- tiene forma de ruta: contiene un separador de ruta (`/` u OS-sep) **o** termina
  en `.md` (case-insensitive para la extensión), **y**
- `P` (absoluto: tal cual; relativo: `Path.cwd() / arg`) existe y es un archivo
  regular (symlinks resueltos).

Si NO es candidato de ruta, se usa la resolución actual por id/stem (paso 1c)
sin cambio alguno. Esto **elimina el shadowing** de un documento cuyo id/stem
coincida con el nombre de un archivo regular en el cwd (el caso patológico de
OQ1) y, a la vez, cubre exactamente los dos bugs reportados (ambos args
contienen `/`). Es la opción (b) recomendada.

Precedencia: la candidatura de ruta se evalúa **antes** de la búsqueda por
id/stem, pero solo dispara cuando la forma es path-like; por tanto un id plano
(`alfa`) nunca se interpreta como ruta aunque exista un archivo homónimo.

### D3 — Routing dual-mode fuera de alcance (resuelve OQ3)
`oc verify <ruta-a-draft> --apply` (o con cualquier flag externo) sigue
ruteando el posicional a `--entity` (modo externo) por la regla actual de
`externo_flags` — comportamiento preexistente, potencialmente confuso pero
distinto. Se declara **fuera de alcance** de este change y se registra como
candidato futuro (`fix-verify-external-positional-path`). No se cambia el
routing.

### D4 — Hint (resuelve OQ2) y extracción de identidad
El hint usa la forma de dry-run, más segura y consistente con el pedido del
usuario: `Para verificarlo usa: oc verify --entity "<identidad>"` (sin
`--apply`). La identidad se obtiene así:
1. intentar parsear frontmatter YAML del archivo; si es un mapping y contiene
   `entidad` como string no vacía → usarla;
2. en cualquier otro caso (sin frontmatter, YAML inválido, sin `entidad`,
   tipo no string) → usar `P.stem`.

El hint se emite **siempre** que el objetivo es un archivo regular existente no
reconocido como documento (caso 3b genérico); nunca es un placeholder
genérico. Para `E_BADFM` (archivo dentro de `00_inbox/10_docs` con frontmatter
inválido) **no** se emite hint `--entity` porque la ubicación sí es de
documento: el problema es el frontmatter, no el tipo de artefacto.

### D5 — E_BADFM sin razón dinámica (resuelve OQ4)
Mensaje fijo: `'<arg>' existe pero su frontmatter no es un documento válido.`
(sin sufijo de razón Pydantic/YAML). Motivo: tests deterministas y sin acoplar
el texto a detalles internos del validador. El diagnóstico detallado ya lo da
`oc validate`/la excepción en contexto de desarrollo; aquí el usuario necesita
saber que el archivo no es un documento válido de vigencia.

### D6 — Dónde vive la clasificación y cómo se propagan los errores
- El core (vigencia) decide y lanza: `FileNotFoundError` con el texto exacto de
  `E_NOEXIST`/`E_NOTDOC`/`E_BADFM` (o una `ValueError`/excepción de dominio
  documentada) **sin** Rich/Typer. El mensaje incluye `<arg>` tal como se
  recibió (el CLI pasa el argumento original) para preservar el contrato de
  texto.
- La CLI captura la excepción y la renderiza roja como `Error: <mensaje>` (mismo
  patrón actual), exit 2, sin escritura.
- Para poder construir el hint con la identidad (que requiere leer el
  frontmatter del archivo candidato), la CLI puede: (a) hacer la detección de
  candidatura+extracción de identidad y llamar a una función core que resuelva
  por ruta, o (b) delegar en core y que core devuelva/eleve el mensaje ya
  completo. Se prefiere (b) o una pequeña función pura en core
  (`extraer_identidad_hint(ruta) -> str`) para mantener la lógica de
  clasificación testeable en core; la CLI solo renderiza. La forma concreta es
  de implementación, pero **la lógica de decisión es de core / testeable sin
  Typer**.

### D7 — Regla de "documento reconocido" (reutilizar, no reinventar)
Un candidato de ruta es documento de vigencia reconocido iff:
- su ruta resuelta está directamente dentro de `base/00_inbox/` o
  `base/10_docs/` (mismo conjunto no recursivo que `rutas_documentos()`), y
- parsea como `DocumentoMetadata` válido.

Consecuencias: un `.md` con frontmatter de documento válido pero fuera de
`00_inbox/10_docs` (p. ej. `_export/x.md`, o una copia en `/tmp`) → **no
reconocido** (`E_NOTDOC`). Un archivo dentro de `00_inbox/10_docs` con
frontmatter roto → `E_BADFM`. Un archivo en subdirectorio de `00_inbox/` → no
reconocido (no recursivo) → `E_NOTDOC`. Esto mantiene una única definición de
"documento gestionado" (la de vigencia actual).

### D8 — Sin escritura en fallos; cuerpo byte-idéntico en éxito
- Cualquier camino de error (E_NOEXIST/E_NOTDOC/E_BADFM/E_INIT/E_CONFIANZA/
  E_CADUCA) sale antes de escribir. Testeado afirmando mtime/contenido intacto.
- En éxito por ruta, se reescribe solo el frontmatter del archivo objetivo
  (`to_frontmatter()` round-trip) y el cuerpo queda byte-idéntico. Solo ese
  archivo cambia.

## Data flow

```
arg
 ├─ precondición proyecto (E_INIT) + validación flags (E_CONFIANZA/E_CADUCA)
 ├─ ¿candidato de ruta? (path-like && exists && is_file)
 │   ├─ sí → ¿reconocido? (en 00_inbox/10_docs no-recursivo && DocumentoMetadata válido)
 │   │        ├─ sí  → actualizar_vigencia sobre esa ruta → ✓ (exit 0)
 │   │        └─ no  → ¿dentro de 00_inbox/10_docs pero frontmatter inválido? E_BADFM : E_NOTDOC(+hint)
 │   └─ no → resolución id/stem actual (rutas_documentos, orden inbox→docs)
 │            ├─ match → actualizar_vigencia → ✓
 │            └─ no match → E_NOEXIST
 └─ render CLI (rojo) / exit code
```

## Risks / Trade-offs

- **(D2) path-like** deja fuera una ruta relativa rara sin `/` y sin `.md`
  (p. ej. `foo` siendo un archivo en cwd). Ese caso cae a id/stem y luego a
  `E_NOEXIST` como hoy — aceptable porque no aparece en los bugs y evita
  shadowing; se documenta en edge case.
- **(D7) documento válido fuera de 00_inbox/10_docs** se rechaza aunque parsee:
  conservador y coherente con "documento gestionado"; evita escribir vigencia en
  copias sueltas. El hint `--entity` sigue siendo útil.
- **Hint con stem** puede ser menos preciso que `entidad`; es el fallback
  determinista y siempre concreto (mejor que nada / mejor que placeholder).

## Migration / Rollout

- Sin migración de datos ni de esquemas. Cambio backward-compatible para todos
  los argumentos existentes (ids/stems y args no-path-like). Solo añade
  comportamiento para args path-like existentes.

## Open Questions

Ninguna abierta: OQ1→D2 (path-like), OQ2→D4 (hint sin `--apply`), OQ3→D3 (fuera
de alcance), OQ4→D5 (mensaje fijo). Si durante implementación aparece un caso no
cubierto (p. ej. encoding del nombre de archivo), se documenta en el delta antes
de codificar.
