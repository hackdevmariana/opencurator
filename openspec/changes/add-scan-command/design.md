# Design: add-scan-command

## Placement

- `core/scan.py` (new): pure functions — link extraction, file selection,
  and scan planning. No Rich, no Typer, no LLM, no `config.yaml`.
- `cli/main.py`: thin `scan` command (argument, `--tipo`, `--apply`),
  validation via `_validar_proyecto_queue`, Rich table, exit codes.
- `tests/core/test_scan.py`, `tests/cli/test_scan.py`: TDD in FASE 2.
- Reuse only: `añadir_item` is the single write path for the queue;
  `perfil_existe` and `clave_para_dedupe` are the single dedup rules.

## CLI interface

```text
oc scan <path> [--tipo autor|obra|concepto] [--apply]

path     single .md file or a directory (recursive)
--tipo   queue type for every candidate; default "autor"; validated
         against TIPOS_COLA before any file is read
--apply  append new entities to _meta/queue.md (default: dry-run)
```

## Extraction patterns

```text
wikilink := "[[" target ( "|" alias )? "]]"
target   := [^[\]\n]+
dollar   := "$" content "$"        ; never part of "$$ ... $$"
```

Wikilink target post-processing, in order:

1. Drop the alias: split on the first `|`.
2. Drop the anchor: split on the first `#` (so `[[#Sección]]` becomes empty
   and `[[Charles Murray#Notas]]` becomes `Charles Murray`).
3. `strip()`; skip if empty.
4. Skip if it starts with `^` (block reference).
5. Skip if it contains `/` (path-like, e.g. `folder/note.md`).
6. Skip if it ends with a known file extension (closed tuple
   `EXTENSIONES_ARCHIVO`: `.md .png .jpg .jpeg .gif .svg .webp .bmp .pdf
   .csv .json .yaml .yml .txt .canvas .excalidraw .mp4 .mp3 .html .zip`),
   which also drops image embeds such as `![[diagrama.png]]`.

Inline marker content:

1. `strip()`; skip if empty.
2. Skip if shorter than 2 characters (drops `$x$`-style math).
3. Skip if it contains any of `\ = ^ _ { }` or any ASCII digit (drops
   `$x^2$`, `$\alpha$`, `$2+2$`). Tradeoff accepted: `$COVID19$` is also
   dropped.

Both patterns: matches inside fenced code blocks (``` and ~~~, region
extends to the next fence of the same character or EOF) and inside inline
backtick spans are excluded before matching; the YAML frontmatter IS
scanned. Code regions are blanked out with spaces of equal length so file
order and offsets stay stable.

`Enlaces` counts pattern matches that survive these skip rules (valid
entity mentions, repeats included). Each unique candidate is then checked
with `validar_entidad`; a failure emits one yellow `Aviso:` per unique
entity and is excluded from the table (it never aborts the batch).

## Traversal and exclusions

```text
seleccionar_archivos(ruta)
  file      -> must end with .md (case-insensitive), else ValueError
  directory -> recursive walk
              at each level: sort names ascending (str)
              prune directories named in EXCLUIDAS at any depth
              collect files with suffix.lower() == ".md"
EXCLUIDAS = {_meta, _export, .obsidian, 00_inbox, raw}
```

Rationale: curatorial intentions live in the user's notes (`10_docs/` and
any other folder of the vault), never in `_meta/`, `_export/`,
`.obsidian/`, the source corpus `00_inbox/` (its `00_inbox/<id>/` chapter
splits are full of wikilinks that belong to the original document) or
`raw/`. The path the user passes explicitly is always honored, even when
its own name is in `EXCLUIDAS`; exclusions apply only to directories
discovered during traversal. Non-`.md` files are ignored silently.

## Deduplication

Three layers, each reusing an existing rule — scan invents no third rule:

1. **Within one run:** key `(tipo, clave_entidad(tipo, entidad))`; the
   first-seen spelling wins and later repeats only raise `Enlaces`.
2. **Already curated:** `perfil_existe(ruta_proyecto, tipo, entidad)` —
   shared `normalizar_autor` for autores (initials, particles, accents,
   double spaces) and `slugificar` for the rest, exactly like
   `queue process` detects existing profiles.
3. **Already queued:** the candidate key must not appear among
   `clave_para_dedupe(item)` of ANY queue item in ANY of the five states.

Layer 3 is deliberately stricter than `añadir_item`, which only blocks the
active states (`pendiente`, `necesita_clarificación`) and re-queues terminal
ones. Scan is automatic and bulk: appending a new `pendiente` line for an
entity that is already `procesado` or `ya_existe` would duplicate lines on
every re-scan. Manual re-queueing keeps working through `oc queue add`,
which keeps its terminal re-queue semantics. Because the key includes
`tipo`, `[concepto] Entropía` does not block `--tipo autor` on
`[[Entropía]]`; the extra visible item is resolved later by
`queue process` (failures must be visible, not silent).

## Planning model

`planificar_escaneo` returns a frozen dataclass:

```text
ResultadoEscaneo
  enlaces: int                 # valid mentions, repeats included
  unicas: int                  # == curadas + en_cola + nuevas
  curadas: int                 # skipped: profile exists
  en_cola: int                 # skipped: key present in any state
  nuevas: Tuple[str, ...]      # first-seen order, first-seen spelling
  avisos: Tuple[str, ...]      # invalid unique entities, one per entity
```

Invariant asserted by tests: `unicas == curadas + en_cola + nuevas`.

## Dry-run and --apply semantics

Dry-run (default):

- Never writes. Prints the Rich table, then the new entities one per line
  (dim, first-seen order) so the curator can review before applying.
- `nuevas > 0`: yellow `Para aplicar: oc scan <path> --apply`, exit 1.
- `nuevas == 0`: yellow `Aviso: sin cambios`, exit 0.

`--apply`:

- Appends each new entity through `añadir_item(tipo=..., entidad=...)` in
  first-seen order (byte-stable header/comments; creates the file with
  `CABECERA_COLA` when missing).
- Green `✓ {n} ítem(s) añadidos a la cola`; `n == 0` → yellow
  `Aviso: sin cambios`, exit 0. Review happens with `oc queue list`.

Report table (Spanish columns, one row): `Enlaces`, `Únicas`,
`Ya curadas`, `Ya en cola`, `Nuevas`.

## Exit codes and messages

- 0: success, or "nothing to do" (yellow messages: `No hay archivos
  Markdown`, `No se detectaron enlaces`, `Aviso: sin cambios`).
- 1: dry-run with `nuevas > 0`, or at least one unreadable file (precedent:
  `oc discover`).
- 2: red `Error: ...` for: uninitialized project (`_meta/` missing,
  suggests `oc init`), path not found, path is not a `.md` file, invalid
  `--tipo`, malformed queue file (`Línea N ...`).

Unreadable file (OSError or UnicodeDecodeError): yellow
`Aviso: <nombre>: <error>`, the file is skipped, the batch continues.

## Idempotency and determinism

- Running `oc scan . --apply` twice yields `nuevas == 0` the second time
  (every entity is already queued as `pendiente`).
- Stable order everywhere: sorted traversal, first-seen entity order,
  counters computed from ordered structures — never from set/dict iteration.
- `--dry-run` and every read path write nothing.

## Error handling and boundaries

- `scan` MUST NOT read `config.yaml` and MUST NOT instantiate an LLM
  (asserted by a test that deletes `config.yaml`).
- Per-file read failures never abort the batch; queue parse failures do
  (exit 2, same as `queue remove`/`clear`).
- Only `añadir_item` writes `_meta/queue.md`; `_meta/queue_drafts/` and
  `_meta/perfiles/` are never touched.

## Performance

One `read_text` per file, at most two `finditer` passes over the cleaned
text, one queue read, and `perfil_existe` per unique candidate (the
implementation MAY memoize the profile name set once per run). Hundreds of
files must complete in seconds; no network, no model.

## Out of scope

- LLM-based typing of entities (a candidate is queued with the run's
  `--tipo`; refinement happens in `queue process`).
- `--contexto`/source-file metadata on generated lines.
- Writing or updating profiles, drafts or frontmatter of scanned notes.
- MCP tool exposure, `queue` grammar changes, `añadir_item` changes.
- New runtime dependencies.

## Resolved decisions

1. **Terminal states:** Confirmed. Scan skips terminal states
   (`procesado`, `ya_existe`); it does not re-queue them. Manual
   re-queueing remains available via `oc queue add`.
2. **Explicit excluded path:** Confirmed. If the user explicitly passes an
   excluded path (e.g. `oc scan 00_inbox`), it is honored. Exclusions apply
   only to directories discovered during recursive traversal.
3. **Unreadable files exit code:** Confirmed exit 1 (consistent with
   `oc discover`). Warnings are printed, the batch continues, but the exit
   code is 1 to signal incomplete scanning.
4. **Dry-run lists new entity names:** Confirmed. The dry-run lists the
   new entities after the table to provide transparency before `--apply`.
5. **Capability name:** Confirmed `core-scan`.
