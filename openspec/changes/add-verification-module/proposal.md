## Summary

Add a deterministic `core-verification` capability and an `oc verify` command that cross-reference existing OpenCurator drafts/profiles against Wikidata, Wikipedia and Wikiquote (via `httpx`) to enrich them with verifiable identifiers, source citations and extracted quotes. The module performs no LLM calls, never modifies queue generation, and degrades safely when offline.

## Motivation

LLM-generated drafts can contain hallucinations (e.g. attributing "La anatomía del Estado" to Charles Murray instead of Murray Rothbard, or inventing non-existent authors). A deterministic post-LLM verification gate stops such errors by checking entities/works against authoritative external sources and recording the evidence in the draft.

This aligns with the FJHSB working criteria (directriz 2: bibliographic search to identify potentially relevant sources to be consulted and verified independently; directriz 4: factual claims must be independently verified against original sources). `oc verify` does not "delegate to AI" — it supplies the verification tool (Q-id, Wikipedia/Wikiquote references) the curator uses to confirm independently.

Architectural separation is deliberate (two commands, two failure modes): `queue process --apply` NEVER touches the network; `oc verify` NEVER calls the LLM. If Wikidata is down, queue keeps working; if the LLM is down, verify keeps working.

## Affected Files

Planning only (no code written in the spec phase):

- **New** `core/verification.py` — deterministic verification module (httpx client with injected transport, matching, cache, enrichment transforms). No LLM.
- `schemas/perfil.py` — optional `VerificacionDraft` / `ObraVerificada` nested models (`extra="forbid"`).
- `cli/main.py` — `oc verify` command (thin adapter: dry-run/apply, delegates to core).
- `tests/core/test_verification_core.py` — core tests (MockTransport, offline).
- `tests/cli/test_verify_cli.py` — CLI tests.
- `tests/schemas/test_perfil_schema.py` — schema extension tests.
- `docs/commands.md` — regenerated.

Not affected: `pyproject.toml` (httpx already a dependency), `core/queue.py`, queue prompts/LLM, `core/ingestion/converters.py`, `core/query.py`, `mcp_server/`.

## Future: `oc wikipedia-audit` (non-goal de este change)

Un comando futuro que compare perfiles de OpenCurator con artículos de
Wikipedia, detecte discrepancias, y genere sugerencias de edición.
Requisitos estimados: OAuth Wikimedia, tokens de edición, parser de
diffs wiki, UI de confirmación antes de editar.
Este capability se especificará en un change separado
(`add-wikipedia-audit`) cuando `core-verification` esté estable.

- El posicional de `oc verify` pasado junto a flags externos actúa como alias
  heredado de `--entity` y hereda el mismo matching multi-fuente; se documenta
  en este change y es candidato a deprecación en un change futuro a favor de
  `--entity` explícito.

## Open Questions

Resolved decisions:
1. Integration: separate `oc verify` (never queue process). Operates on existing `_meta/queue_drafts/` and `_meta/perfiles/`; enriches only; `--dry-run` default, `--apply` writes; re-verification = re-run. (decision 1)
2. `## Referencias` untouched; new `## Fuentes externas` section for APA citations; `## Frases destacadas` for Wikiquote. (decision 2)
3. httpx only, no `wikipedia-api` (UA/rate-limit control, Wikidata has no wrapper, MockTransport). (decision 3)
4. `oc wikipedia-audit` deferred to future change (this proposal section). (decision 4)
5. Confidence: alta/media verified+Q-id (media records `confianza: media`); baja = verificado:false + `candidatos_wikidata` list (all candidates, no single Q-id); not found = verificado:false + `entidad_no_encontrada_en_wikidata`. (decision 5)
6. Cache: `_meta/verification_cache/index.json` (query→qid TTL 7d, body_hash) + per-Q-id payload JSON (TTL 90d); search results NOT cached; `--refresh` global + `--entity` granular. (decision 6 + refinement)
7. Endpoints: Action API `wbsearchentities` for search + REST v1 `/entities/items/{qid}(/statements)` for data; UA on all; 10 req/s + exponential backoff on 429 (1s,2s,4s, max 3). (decision 7)
8. Two-pass order (autores/conceptos then obras) so P50 cross-ref uses Pass 1 Q-ids; unresolved author caps work at `media` with `autor_no_resuelto_para_crossref` (never `alta`). (decision 8)
9. Source of truth for works = frontmatter `obras` only; body-vs-frontmatter mismatch emits yellow warning, never invents entries. (decision 9)
10. `verificacion=None` is omitted by serialization (`exclude_none`); queue-generated drafts remain byte-identical. (decision 10)
11. `--lang` fixed to `es`; other values → red error exit 2. (decision 11)
12. Re-run with no Wikiquote quotes preserves a previous `## Frases destacadas` block. (decision 12)

Minor open questions (recommended defaults applied in this spec):
- APA year: use latest revision timestamp year from the page API when available, else UTC year of verification; recorded alongside `fecha_verificacion`.
- Language fixed to `es` (es.wikipedia/es.wikiquote, Wikidata `language=es`) — multilingual support is a future non-goal.
- Wikiquote: at most 5 quotes, in API order, quoted lines only.
- Verification does NOT change `estado`/`origen`/`entidad` of the draft/profile (verification is not curation).
13. `--entity` matching is bidirectional ordered subsequence over normalized tokens (shorter side ≥2) plus equality over `entidad`/`variantes`/slug; fixes the observed `--entity "Murray Rothbard"` miss (short filter → long slug), not only the Huerta case (long filter → short slug). (user)
14. N>1 matches → process all (dry-run and `--apply` symmetric) + yellow ambiguity warning in BOTH modes stating filter/count/file names (framing, not table repeat); divergence from `oc scan` justified by command contract. (user)
15. Positional+external-flags is an `--entity` alias and inherits the same matching; documented, possible future deprecation. (user)
