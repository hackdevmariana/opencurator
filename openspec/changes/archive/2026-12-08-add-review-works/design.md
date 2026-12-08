# Design: add-review-works

## Context
`core.query` already exposes pure inventory functions (`listar_documentos`, `estadisticas`) that the CLI renders with Rich, and the CLI already rewrites frontmatter in place (`rename` updates `id`, `añadir_nota` appends notes). Authorship review fits the same split: grouping and ordering are pure core logic; prompting, rendering and file writes stay in the CLI.

## Goals / Non-Goals
**Goals:**
- A deterministic, pure inventory of works per normalized author for humans to review.
- An interactive flow that assigns authors to unattributed (`?`) works and corrects misattributed registered (`✓`) works.
- CSV export for offline review.

**Non-Goals:**
- Tracking wrong attributions automatically (that remains `oc generate profile`'s `_verificar_autoria` concern); the original `✗` state and the "mark as unknown" option are removed per the simplification decision.
- Persisting a "confirmed" state (the schema has no such field; confirmation just advances the flow).
- Reading `config.yaml` or calling the LLM.

## Decisions
1. **`ObraResumen`** is a frozen dataclass in `core/query.py`: `id`, `titulo`, `autor_original: str | None` (None when the document has no/empty `autor`), `ruta: Path`.
2. **`listar_obras_por_autor(base)`** walks `rutas_documentos`, skips invalid frontmatter as `listar_documentos` does, and emits one `(autor, título)` pair per normalized author of each document (a multi-author document appears under every author). Documents with no `autor` (absent or empty) go under the `desconocido` key with `autor_original=None`; author strings that normalize to `""` are ignored. The dict is ordered by author key and each list by `titulo.casefold()`. A missing project raises the usual `FileNotFoundError` mentioning `oc init`.
3. **Statuses are only two** (user decision): `?` = `autor_original is None` (only in the `desconocido` group), `✓` = any recorded author. There is no `✗`.
4. **Menu** (per author group, `Prompt.ask` numbered like `checknames`): `1` Confirmar todas las marcadas con ✓ (no file change; advances), `2` Asignar autor a una obra sin autor (?) (only offered when the group has `?` works; pick by number among `?` works, then `Prompt.ask("Nuevo autor:")`; blank input cancels), `3` Corregir autor de todas las obras de este grupo (only offered when the group has works with a recorded author; asks only for the new author, no work selection, and rewrites every work of the group; blank input cancels), `4` Saltar este autor, `5` Salir. Options are re-listed dynamically, so a group with only `?` works offers `1`, `2`, `4`, `5` and a group with only `✓` works offers `1`, `3`, `4`, `5`. After a successful correction the inventory is re-read and the same group repainted while it still exists; since every work moved together, the group usually disappears and the command advances; option 2 keeps advancing to the next author.
5. **Assigning or correcting an author** happens in the CLI: read the file, `DocumentoMetadata.desde_markdown`, `model_copy(update={"autor": [nuevo_autor]})`, write `to_frontmatter() + cuerpo` preserving the body byte-for-byte (same pattern as `rename`/`añadir_nota`). Both options share `_asignar_autor`; option 2 applies it to the chosen `?` work and advances, option 3 applies it to every work of the group, prints `✓ N obra(s) actualizada(s)` and repaints the group.
6. **Flag precedence**: `--export-csv` and `--dry-run` are both non-interactive (export wins when combined); interactive mode only runs with neither. `--unknown-only` restricts to the `desconocido` group first, then `--author` filters by token-subset over `normalizar_autor` ("mises" matches the key "ludwig mises").
7. **Recompute on every paint**: `_revisar_grupo(base, clave)` re-calls `listar_obras_por_autor` at the top of its loop, so an obra assigned or corrected in a previous group, or corrected inside the current group, no longer shows under the old key (the group may come up empty and is skipped).
8. **CSV**: UTF-8, header `autor,título,id,ruta`; `autor` is `autor_original` or `desconocido`; `ruta` is the path string as stored by `ObraResumen`.
9. **Exit codes**: 0 on success (including an empty project, which prints a "no works" message); 2 on a missing project, an unreadable/unwritable `--export-csv` path, or any frontmatter rewrite failure, all via `_manejar_errores` with no traceback.

## Risks / Trade-offs
- **Assigning or correcting replaces the whole `autor` list** with `[nuevo_autor]`; a multi-author registered work collapses to the single corrected author, removing it from the other author groups too (the user chose this over merge/append semantics for simplicity).
- **No persistence of confirmations**: rerunning the command starts over; acceptable because confirmation changes nothing.
- **Snapshot + recompute** means an author group whose works were all reassigned is skipped silently.

## Alternatives Rejected
- A pure core `asignar_autor(...)` write helper: rejected for this change because the user specified the `model_copy` + rewrite in the command, and the CLI already owns comparable frontmatter writes.
- Keeping the `✗` status: rejected by the user — within a normalized group every work matches by construction; misattribution is `oc generate profile`'s concern.
