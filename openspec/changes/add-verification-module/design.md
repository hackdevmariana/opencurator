## Architecture: two commands, two failure modes

- `queue process --apply` NEVER touches the network and never writes `verificacion`.
- `oc verify` NEVER calls the LLM and never generates content.
- `oc verify [--dry-run|--apply] [--refresh] [--entity <nombre>] [--lang es]` operates on existing targets only: `_meta/queue_drafts/*.md` and `_meta/perfiles/*.md` (stable path order, drafts then profiles, lexicographic). Default is dry-run (report what would be written, write nothing).
- `--lang` accepts only `es` in this change (multilingual is a non-goal); any other value MUST fail with a red error and exit 2.
- Re-verification is re-running `oc verify --apply` (idempotent, replace-or-append sections).

This keeps failures isolated: Wikidata down → queue still works; LLM down → verify still works.

## API integration

| Source | Endpoint (exact) | Purpose | Key response fields |
|---|---|---|---|
| Wikidata search (Action API) | `GET https://www.wikidata.org/w/api.php?action=wbsearchentities&format=json&search={nombre}&language={lang}&limit=5&type=item` | candidate Q-ids (never cached) | `search[]: {id, label, description, match{type}}` |
| Wikidata entity (REST v1) | `GET https://www.wikidata.org/w/rest.php/wikibase/v1/entities/items/{qid}` | labels, aliases, sitelinks, statements | `id, labels, aliases, sitelinks, statements` |
| Wikidata statements (REST v1) | `GET .../v1/entities/items/{qid}/statements?property={P}` | property values | `[{property:{id}, value:{type,content}}]` (or `mainsnak.datavalue` per v1 shape) |
| Wikipedia (Action API) | `GET https://{lang}.wikipedia.org/w/api.php?action=query&format=json&prop=extracts\|pageimages\|info\|revisions&rvprop=timestamp&inprop=url&redirects=1&titles={titulo}&exintro=1&explaintext=1` | summary, canonical URL, revision year | `query.pages[*]: {title, extract, fullurl, revisions[0].timestamp}` |
| Wikiquote (Action API) | `GET https://{lang}.wikiquote.org/w/api.php?action=query&format=json&prop=extracts&explaintext&redirects=1&titles={titulo}` | quote lines | `query.pages[*]: {extract}` |

Properties extracted (deterministic): P569 (birth), P570 (death), P50 (author of work), P577 (publication date), P212/P957 (ISBN-13/10), P123 (publisher), P1476 (title), P31 (instance of).

HTTP client: `httpx.Client` injected as `client: Optional[httpx.Client] = None` (pattern from `core/llm/ollama.py`) so tests use `httpx.MockTransport`. No new dependencies.

## Entity processing order (two-pass)

Verification MUST process targets in two deterministic passes within a single run:

1. **Pass 1 (autores/conceptos):** resolve entities of type `autor` and `concepto` first (stable lexicographic path order within the pass), building an in-memory map `nombre_normalizado → wikidata_qid` for entities that reach `alta` or `media` confidence. This map is also seeded from cached/indexed resolutions.
2. **Pass 2 (obras):** resolve entities of type `obra`. For each work, attempt P50 cross-reference using the Pass 1 (or cache) author→Q-id map.

Rules derived from the two-pass order:
- An obra whose author cannot be resolved to a Q-id (author absent from the map, not in cache, not resolvable) MUST NOT reach `confianza: alta`. Its maximum confidence is `media` and the result MUST record `razon: autor_no_resuelto_para_crossref` (even when `verificado: true`).
- A test MUST cover: an obra processed in the same run as its autor resolves P50 using the Q-id produced by Pass 1 (no pre-existing cache).

## Matching rules (deterministic)

- Normalize names with shared project functions: `normalizar_autor` for author/person entities and `slugificar` for obra/concept title comparison (`core/names.py` / `schemas/documento`). No third normalization.
- **alta**: exactly one candidate whose label or alias is an exact normalized match to the entity (or one of its declared variants); for an obra, an author Q-id MUST be known and the work's P50 MUST include it. Single clear match with cross-reference satisfied.
- **media**: exactly one surviving candidate but the match is partial (normalized containment or alias-only) or required cross-reference fields are missing (e.g. work author unknown/unresolved) → `verificado: true` but record `confianza: media` and, when the author could not be resolved for cross-reference, `razon: autor_no_resuelto_para_crossref`.
- **baja**: two or more plausible candidates remain → `verificado: false`, `razon: candidatos_ambiguos`, `candidatos_wikidata: [all Q-ids in search order]` (no single Q-id attached).
- **not found**: zero candidates → `verificado: false`, `razon: entidad_no_encontrada_en_wikidata`.
- Cross-reference (works): if the draft's author can be resolved to a Q-id (Pass 1 map or cache), verify P50 matches; a P50 mismatch rejects the candidate. If no author Q-id can be resolved, the candidate may be accepted only at `media` (never `alta`).

## Data model

```yaml
verificacion:
  wikidata_qid: Q310795          # alta/media only
  verificado: true
  confianza: alta|media          # when verificado true
  fecha_verificacion: '2026-12-30T15:00:00Z'
  razon: verificacion_pendiente|sin_conexion|error_api|entidad_no_encontrada_en_wikidata|candidatos_ambiguos|autor_no_resuelto_para_crossref
  candidatos_wikidata: [Q310795, Q456789]   # baja only, all candidates
  obras_no_verificadas: true     # statements phase failed after search OK
  obras:
    - titulo: La ética de la libertad
      wikidata_qid: Q3822042
      año: 1982
      isbn: '978-8472090743'
      verificado: true
    - titulo: El derecho a la propiedad privada
      verificado: false
      razon: obra_no_encontrada_en_wikidata
      marcado_como: ia_no_verificada
```

Pydantic (`extra="forbid"`): `ObraVerificada` (titulo req, verificado req) and `VerificacionDraft` (verificado req, fecha_verificacion req). Added as optional `verificacion: VerificacionDraft | None = None` to `PerfilDraft` (delta `perfil-schema`).

## Source of truth for works

`oc verify` MUST read the list of works to verify ONLY from structured frontmatter (`PerfilDraft.obras` / the `obras` key). It MUST NOT parse `## Obras mencionadas` (or any other body section) to discover works. If the body mentions works that are not present in frontmatter `obras`, the command MUST emit a yellow warning naming the file and the discrepancy, but MUST NOT invent frontmatter entries.

## Enrichment transforms

- Operates on existing files; never creates drafts. Two target kinds:
  - `_meta/queue_drafts/*.md` (queue drafts, `PerfilDraft` schema): load frontmatter → merge `verificacion` → validate `PerfilDraft` → `to_frontmatter()` + (body with section transforms). Frontmatter re-serialized via model; body preserved except deliberate section transforms.
  - `_meta/perfiles/*.md` (curated, free-form frontmatter): parse YAML mapping → insert/replace `verificacion` key (textual block insertion before closing `---` to preserve other keys/formatting) + section transforms on body. No `PerfilDraft` validation (profiles are not queue drafts).
- Body transforms (deterministic, idempotent):
  - `## Frases destacadas`: if a new quote set is available (>= 1 quote), insert immediately before `## Referencias` when absent, or replace its own prior block when present. If a re-run produces NO quotes (Wikiquote failure/empty) but a previous `## Frases destacadas` block exists, the module MUST preserve the previous block unchanged (no deletion of curator-visible content on transient failure).
  - Placement fallback when `## Referencias` is missing (profiles without that section): insert `## Frases destacadas` immediately before `## Fuentes externas` if present, otherwise append at end; `## Fuentes externas` is always appended at end (or replaces its own prior block).
  - Max 5 quotes, API order. Format: `> "{texto}"\n> — {entidad} (Wikiquote, {qid})`. Only written when >= 1 quote is available (first write) or when replacing with a non-empty fresh set.
  - `## Fuentes externas`: append at end (after `## Referencias` block when present) if absent; replace if present. Lines only for resolved sources:
    - `- Wikipedia. ({año}). {Título}. *Wikipedia*. {url}`
    - `- Wikiquote. ({año}). {Título}. *Wikiquote*. {url}`
    - `- Wikidata. ({año}). {Título}. {Q-id}. https://www.wikidata.org/wiki/{Q-id}`
  - `## Referencias` is NEVER modified (byte-preserved). All other existing sections byte-preserved.
- `estado`, `origen`, `entidad`, `tipo` and all existing frontmatter keys unchanged. Verification does not curate.

## Error handling & fallback matrix

| Phase | Failure | Frontmatter result | Draft/profile | Batch |
|---|---|---|---|---|
| search (wbsearchentities) | network/5xx/429-exhausted/parse | `verificado:false`, `razon: verificacion_pendiente` (or `sin_conexion`/`error_api`) | written/enriched (or dry-run reported) | continue; yellow warning |
| entity/statements (REST v1) after search OK | network/5xx/429-exhausted/parse | `verificado:true` (Q-id kept), `confianza` set, `obras_no_verificadas:true` | written | continue; yellow warning |
| Wikipedia/Wikiquote fetch | failure | no Wikipedia/Wikiquote citation/quotes; verification of Wikidata still applies | written | continue; yellow warning |
| no candidates | — | `verificado:false`, `razon: entidad_no_encontrada_en_wikidata` | written | continue |
| ambiguous (baja) | — | `verificado:false`, `razon: candidatos_ambiguos`, `candidatos_wikidata:[...]` | written | continue |
| project not initialized | — | — | not written | exit 2 (AGENTS) |
| no targets | — | — | — | yellow "No se ..." exit 0 (AGENTS) |

No failure aborts the batch. Failures are not silent: yellow warning per entity + reason recorded in frontmatter.

## Caching

`_meta/verification_cache/`:
- `index.json`: `{ "<sha256(query_key)>": { "qid": "Q...", "timestamp": "<ISO>", "body_hash": "<sha256>" } }` — maps normalized query (`tipo` + normalized name + lang) to resolved Q-id. TTL **7 days**. Only stored for resolved (alta/media) outcomes; **search result lists are NOT cached**.
- `<sha256(qid)>_entity.json`: raw/canonical entity+statements payload used for verification. TTL **90 days**. Keyed by Q-id.
- `--refresh` ignores cache for all targets; `--entity <nombre>` invalidates/ignores cache only for that entity's query key and Q-id payload.
- `body_hash` (sha256 of payload JSON) detects real upstream changes; stored in index for observability.
- Cache reads/writes are best-effort: a corrupt/missing cache entry is treated as a miss (never aborts).

## Rate limiting, User-Agent, backoff

- `User-Agent: OpenCurator/1.0 (https://opencurator.net; contact@opencurator.net)` on every request to Wikidata/Wikipedia/Wikiquote.
- Rate limit: min interval 100 ms between requests (<= 10 req/s). Deterministic (sleep-based; in tests inject a no-op sleeper/clock).
- 429: exponential backoff 1s, 2s, 4s — max 3 attempts; then treat as phase failure per matrix.
- Timeouts: explicit (e.g. 10s) via httpx; timeout = phase failure.

## Dependency decision (httpx only)

No new dependency. `httpx` is already in `pyproject.toml` and used in `core/llm/ollama.py` with injectable `MockTransport`. Adding `wikipedia-api` would (a) give a second UA/rate-limit surface we don't control, (b) cover only Wikipedia (not Wikidata/Wikiquote), (c) make mocking depend on wrapper internals. httpx + documented endpoints keeps control and testability.

## Impact on existing tests

- `PerfilDraft` gains optional `verificacion` (default `None`) — existing schema/queue tests remain valid (field absent). Schema tests extended, not broken.
- **Serialization (MUST hold):** `to_frontmatter()` / `model_dump(exclude_none=True, ...)` MUST omit the `verificacion` key when it is `None`. Therefore drafts produced by `queue process` (which never sets `verificacion`) remain byte-identical to today's output. Task 2.1 MUST confirm this with a test; any existing test that wrongly assumes the `verificacion` key is always present in unverified drafts MUST be corrected in task 2.1 (not left to later tasks).
- No existing command behavior changes (`queue process`, `enrich-profiles`, `generate quotes` untouched).
- `## Referencias` section remains owned by `enrich-profiles`; verify never rewrites it.

## Compliance (FJHSB mapping)

| Directriz / prohibición | Cómo la satisface este change |
|---|---|
| D4. Referencias/citas/afirmaciones fácticas deben verificarse de forma independiente | `oc verify` enlaza Q-id/Wikipedia/Wikiquote para verificación humana independiente; no declara "verdad" automática. |
| P3. Prohibido presentar como propio contenido generado por IA | El borrador sigue marcado `origen: queue`/pendiente; `verificacion` es evidencia de contraste, no autoría; citas de Wikiquote llevan atribución explícita. |
| D2. Búsqueda bibliográfica asistida permitida (identificar fuentes potencialmente relevantes, a verificar) | La búsqueda Wikidata/Wikipedia identifica fuentes relevantes; la decisión/uso queda al curador. |
| D5. IA como herramienta de análisis bajo supervisión | Módulo determinista, sin LLM, con fallos visibles (no silenciosos) y trazabilidad (`fecha_verificacion`, candidatos). |
| No delegación en IA (verificación humana obligatoria) | `verificado` registra contraste con fuentes externas, no sustituye la revisión del curador; baja ambigüedad no auto-resuelve (lista candidatos). |
| Fallback honesto | Sin red/API → `verificacion_pendiente`/razón explícita, nunca "verificado" falso por omisión. |

## Test plan

Core (`tests/core/test_verification_core.py`) with `httpx.MockTransport` canned JSON:
- matching: alta (exact label), media (alias/partial, sets confianza media), baja (2 candidates → candidatos_wikidata, no qid), not found.
- two-pass / cross-reference: obra processed in the same run as its autor uses Pass 1 Q-id (no pre-existing cache) to satisfy P50; author Q-id mismatch rejects candidate; obra with unresolvable author → max media + `razon: autor_no_resuelto_para_crossref` (never alta).
- source of truth: only frontmatter `obras` are verified; extra works mentioned only in body → yellow warning, no invented frontmatter entries.
- fallback: search 429x3 → verificado:false verificacion_pendiente, obra ia_no_verificada; statements fail after search OK → verificado:true + obras_no_verificadas:true.
- backoff: 429,429,200 → succeeds on 3rd; counts/interval respected.
- UA header present on every request.
- cache: hit within TTL (no HTTP), miss after TTL, `--refresh` bypasses, `--entity` granular, corrupt cache = miss, search never cached.
- enrichment: inserts `## Frases destacadas` before `## Referencias`, appends `## Fuentes externas`, idempotent re-run replaces sections, `## Referencias` byte-identical, other sections preserved; missing `## Referencias` uses placement fallback; re-run with no Wikiquote quotes preserves previous `## Frases destacadas`.
- serialization: `PerfilDraft(verificacion=None).to_frontmatter()` does NOT emit `verificacion` (queue drafts byte-identical).
- no LLM: assert no LLM client invoked (module has no LLM parameter).

Schema (`tests/schemas/test_perfil_schema.py`): valid `verificacion` accepted; unknown nested field rejected; missing `verificado` rejected; `verificacion: None` round-trip omits key.

CLI (`tests/cli/test_verify_cli.py`): dry-run writes nothing and reports; `--apply` writes frontmatter+sections; `--refresh`/`--entity`; project not initialized → exit 2; no targets → yellow exit 0; network failure → yellow exit 0 and frontmatter marks pendiente; `--lang xx` → red exit 2.

## Resolved decisions

1. Separate command (`oc verify`), never queue/network cross. (user)
2. `## Fuentes externas` new; `## Referencias` untouched. (user)
3. httpx only. (user)
4. `wikipedia-audit` deferred (proposal). (user)
5. Confidence rule + `candidatos_wikidata` for baja. (user)
6. Cache 7d query→qid index + 90d Q-id payload; search not cached; body_hash; `--refresh`/`--entity`. (user)
7. Hybrid endpoints: wbsearchentities (search) + REST v1 entities/statements (data). (user + API verification)
8. Two-pass entity order (autores/conceptos → obras) so P50 can use Pass 1 Q-ids; unresolved author caps work at `media` with `autor_no_resuelto_para_crossref`. (user)
9. Source of truth for works = frontmatter only; body mismatch warns. (user)
10. `verificacion=None` omitted from serialization; queue drafts byte-identical. (user)
11. `--lang` fixed to `es` (invalid → exit 2). (user)
12. Re-run with no Wikiquote quotes preserves previous `## Frases destacadas`. (user)

## Entity selection: --entity fuzzy matching

**Problem (observed, empirically).** `oc verify --apply --entity "Murray Rothbard"` printed `No se encontraron borradores ni perfiles para verificar.` on a vault containing `murray-n-rothbard.md` (`entidad: Murray N. Rothbard`). The filter normalizes to `murray rothbard` (2 tokens) while the stored slug normalizes to `murray n rothbard` (3 tokens); the old selector compared only `entidad` (fallback to `p.stem` when `entidad` was absent) with exact equality over three normalization variants and never consulted `variantes` or the slug. The symmetric case is real too (long filter, short stored slug: `--entity "Jesús Huerta de Soto"` vs `huerta-de-soto.md` / `entidad: Huerta de Soto`).

**Rule.** Three sources: frontmatter `entidad`, frontmatter `variantes`, and the file slug (basename without `.md`, hyphens as token separators). Shared normalization only (`normalizar_autor` for `autor` targets, `slugificar` otherwise); no third normalization. A target matches when:
- the normalized filter equals the normalized `entidad` or any normalized `variantes` entry or the normalized slug (exact equality, any token count); OR
- the filter's token sequence and the slug's token sequence match as ordered subsequences in EITHER direction (filter→slug or slug→filter), PROVIDED the shorter of the two sequences has at least 2 tokens. Gaps allowed, order preserved, evaluation after shared normalization.

The subsequence is evaluated in both directions after shared normalization and the shorter side MUST have ≥2 tokens. This is what fixes the observed `--entity "Murray Rothbard"` miss (short filter → long slug), not only the Huerta case (long filter → short slug).

**Traces (normalized).**

| Filtro | Slug (tokens) | Veredicto | Regla |
|---|---|---:|---|
| `Murray Rothbard` (`murray rothbard`, 2) | `murray-n-rothbard` (`murray n rothbard`, 3) | ✓ | subsecuencia filtro→slug (bug observado) |
| `Jesús Huerta de Soto` (`jesus huerta soto`, 3) | `huerta-de-soto` (`huerta soto`, 2) | ✓ | subsecuencia slug→filtro |
| `Huerta de Soto` | `huerta-de-soto` (`entidad: Huerta de Soto`) | ✓ | igualdad exacta en `entidad` |
| `Murray` (1) | `murray-n-rothbard` (3) | ✗ | piso: subsecuencia deshabilitada, igualdad falla |
| `rothbard murray` (2) | `murray-n-rothbard` (3) | ✗ | orden no preservado en ninguna dirección |
| `david` (1) | `david` (1, sin `entidad`) | ✓ | igualdad exacta en slug (sin mínimo) |
| `Jesus David` (2) | `david` (1) | ✗ | piso: lado más corto = 1 token |

**Rationale.** Bidirectionality is required because both real situations occur in an Obsidian vault (user types the short name, vault stores the long one, and vice versa). The ≥2-token floor on the shorter side plus order preservation keeps matching deterministic and prevents mass matches (`--entity "David"` cannot sweep by subsequence). Equality is never floored (exact is exact).

**N > 1.** All matches are processed (dry-run and `--apply` symmetric) with a yellow warning that frames the ambiguity: `⚠️ El filtro 'X' matchea N archivos: a.md, b.md, ...` (it does not repeat the results table, which the command already lists). Divergence from `oc scan` (warning only in dry-run) is justified: `oc scan`'s dry-run is the default review gate, while `--entity` is a targeted filter that users may pass directly to `--apply`.

**Positional alias.** A positional argument passed together with external flags is interpreted as `--entity` and inherits this same matching (no second code path for the same intent). This is an inherited convenience; a future change may deprecate it in favor of explicit `--entity`.

## Resolved decisions (addendum)

13. `--entity` matching is bidirectional ordered subsequence over normalized tokens (shorter side ≥2) plus equality over `entidad`/`variantes`/slug; fixes the observed `--entity "Murray Rothbard"` miss, not only the Huerta case. (user)
14. N>1 matches → process all + yellow ambiguity warning in BOTH dry-run and `--apply` (framing, not table repeat); divergence from `oc scan` justified by command contract. (user)
15. Positional+external-flags is an `--entity` alias and inherits the same matching; documented, possible future deprecation. (user)
