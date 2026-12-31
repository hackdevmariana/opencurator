## ADDED Requirements

### Requirement: verification MUST resolve entities against Wikidata without an LLM
The system MUST provide a deterministic `core.verification` module that resolves a target entity against Wikidata using an injected `httpx.Client` and MUST NOT call any LLM provider.

Search MUST use the MediaWiki Action API `GET https://www.wikidata.org/w/api.php?action=wbsearchentities&format=json&search={nombre}&language={lang}&limit=5&type=item`. Entity data and statements MUST use the stable Wikibase REST v1 API `GET https://www.wikidata.org/w/rest.php/wikibase/v1/entities/items/{qid}` and `GET .../entities/items/{qid}/statements?property={P}`.

Every request MUST include the User-Agent `OpenCurator/1.0 (https://opencurator.net; contact@opencurator.net)`. The client MUST enforce a rate limit of at most 10 requests per second and MUST retry an HTTP 429 response with exponential backoff (1s, 2s, 4s), at most 3 attempts total; after exhaustion it MUST degrade per the failure-handling requirement instead of raising. Request timeouts MUST be treated as phase failures.

The module MUST extract, when present: P569 (birth), P570 (death), P50 (author), P577 (publication date), P212/P957 (ISBN-13/10), P123 (publisher), P1476 (title), P31 (instance of).

#### Scenario: a known author is resolved to a Q-id
- **WHEN** verification searches for "Murray Rothbard" and Wikidata returns a single exact match `Q297079`
- **THEN** the result carries `wikidata_qid: Q297079` and the extracted person fields available from statements

#### Scenario: every request carries the required User-Agent and respects rate limiting
- **WHEN** verification performs multiple API requests in one run
- **THEN** each request includes the configured User-Agent header and no more than 10 requests are issued per second

#### Scenario: a 429 response is retried with backoff then degrades
- **WHEN** an endpoint returns HTTP 429 for three consecutive attempts
- **THEN** the client waits with exponential backoff (1s, 2s, 4s) between attempts and, after the third attempt, records a phase failure without aborting the batch

### Requirement: verification matching MUST be deterministic and assign confidence levels
Matching MUST be deterministic for the same inputs and MUST use the project's shared normalization (`normalizar_autor` for author/person entities, `slugificar` for obra/concept comparison). The module MUST NOT invent a third normalization.

Verification MUST run in two passes within a batch: Pass 1 resolves `autor` and `concepto` targets (building a normalized-name → Q-id map for alta/media resolutions, also seeded from cache); Pass 2 resolves `obra` targets and uses that map for P50 cross-reference.

Confidence levels:
- **alta**: exactly one candidate whose label or alias is an exact normalized match to the entity (or one of its declared variants); for an obra, an author Q-id MUST be known and the work's P50 MUST include it (a mismatch rejects the candidate).
- **media**: exactly one surviving candidate but the match is partial (normalized containment or alias-only) or required cross-reference fields are missing; the result is verified with `confianza: media`. An obra whose author cannot be resolved to a Q-id MUST be capped at `media` with `razon: autor_no_resuelto_para_crossref` and MUST NOT reach `alta`.
- **baja**: two or more plausible candidates remain; the result MUST NOT attach a single Q-id. It MUST record `verificado: false`, `razon: candidatos_ambiguos`, and `candidatos_wikidata` listing ALL candidate Q-ids in search order.
- **not found**: zero candidates; the result MUST record `verificado: false`, `razon: entidad_no_encontrada_en_wikidata`.

#### Scenario: a single exact match yields alta confidence
- **WHEN** search returns exactly one candidate whose normalized label equals the normalized entity
- **THEN** the result is `verificado: true` with `confianza: alta` and that candidate's Q-id

#### Scenario: a work whose P50 mismatches the known author is rejected
- **WHEN** a work candidate's P50 author Q-id does not match the draft author's known Q-id
- **THEN** that candidate is rejected and does not produce a verified match

#### Scenario: a work uses the Pass 1 author Q-id in the same run
- **WHEN** an autor target resolves to Q-id Q1 in Pass 1 and an obra target referencing that author is verified in Pass 2 of the same run with no pre-existing cache
- **THEN** the obra cross-references P50 against Q1 and can reach `alta` only if P50 contains Q1

#### Scenario: an unresolved author caps obra confidence at media
- **WHEN** an obra target's author cannot be resolved to any Q-id (not in Pass 1 map, not in cache)
- **THEN** the obra result is at most `confianza: media` with `razon: autor_no_resuelto_para_crossref` and never `alta`

#### Scenario: ambiguous candidates yield baja with the full candidate list
- **WHEN** search returns "Charles Murray" and "Murray Rothbard" as plausible candidates for "Murray"
- **THEN** the result is `verificado: false`, `razon: candidatos_ambiguos`, and `candidatos_wikidata` contains both Q-ids in order, with no single `wikidata_qid`

#### Scenario: no candidates yields not found
- **WHEN** search returns no candidates for an entity
- **THEN** the result is `verificado: false` with `razon: entidad_no_encontrada_en_wikidata`

### Requirement: Wikiquote extraction MUST attribute every extracted quote
The module MUST fetch Wikiquote content via `GET https://{lang}.wikiquote.org/w/api.php?action=query&format=json&prop=extracts&explaintext&redirects=1&titles={titulo}` and extract at most 5 quoted lines in API order. Each quote MUST carry attribution to the entity name and, when known, the Wikidata Q-id (e.g. `— Murray Rothbard (Wikiquote, Q310795)`). The `## Frases destacadas` section MUST be written only when at least one quote is extracted.

#### Scenario: quotes are extracted with attribution
- **WHEN** Wikiquote returns an extract containing quoted lines for a resolved entity with Q-id
- **THEN** up to 5 quotes are rendered in order, each attributed with the entity name and Q-id

#### Scenario: no quotes produces no Frases destacadas section
- **WHEN** Wikiquote returns no extract or no quotable lines
- **THEN** no `## Frases destacadas` section is added and a yellow warning MAY be reported

### Requirement: external citations MUST use the agreed source formats
When a source is resolved, the module MUST render `## Fuentes externas` entries in these formats:
- `- Wikipedia. ({Año}). {Título}. *Wikipedia*. {url}`
- `- Wikiquote. ({Año}). {Título}. *Wikiquote*. {url}`
- `- Wikidata. ({Año}). {Título}. {Q-id}. https://www.wikidata.org/wiki/{Q-id}`

The year MUST be the UTC year of the source's last revision timestamp when available, otherwise the UTC year of `fecha_verificacion`. Only resolved sources are listed.

#### Scenario: a fully resolved entity produces three citation lines
- **WHEN** Wikipedia, Wikiquote and Wikidata are all resolved for an entity
- **THEN** `## Fuentes externas` contains one line per source in the agreed format with deterministic year and URL

### Requirement: enrichment MUST add verification data without touching ## Referencias
The module MUST enrich an existing draft or profile by adding a `verificacion` frontmatter block and, when available, the `## Frases destacadas` and `## Fuentes externas` body sections. It MUST NOT create new content files, MUST NOT change `entidad`, `tipo`, `estado`, `origen`, or any existing frontmatter key, and MUST NOT modify the `## Referencias` section (byte-preserved).

The source of truth for works to verify is the structured frontmatter `obras` list only. The module MUST NOT parse the `## Obras mencionadas` body section to discover works. If the body mentions works not present in frontmatter `obras`, the module MUST emit a yellow warning naming the file and MUST NOT invent frontmatter entries.

Section placement is deterministic and idempotent: `## Frases destacadas` is inserted immediately before `## Referencias` when absent, or replaces its own prior block (up to the next `## ` heading) when present. If `## Referencias` is absent, `## Frases destacadas` is inserted immediately before `## Fuentes externas` when present, otherwise appended at end. `## Fuentes externas` is appended at end (or replaces its own prior block). A re-run that produces no new Wikiquote quotes MUST preserve an existing `## Frases destacadas` block unchanged. All other body content is preserved byte-for-byte.

For queue drafts under `_meta/queue_drafts/` the frontmatter MUST be validated with `PerfilDraft` before writing. For curated profiles under `_meta/perfiles/` (free-form frontmatter) the module MUST preserve existing frontmatter keys/values and add or replace only the `verificacion` key (no `PerfilDraft` validation).

#### Scenario: enriching a draft preserves Referencias and is idempotent
- **WHEN** `oc verify --apply` is run twice on the same draft
- **THEN** the second run produces the same file content (sections replaced, not duplicated) and `## Referencias` remains byte-identical to its original content

#### Scenario: a re-run without new quotes preserves existing Frases destacadas
- **WHEN** a file already contains `## Frases destacadas` and a re-run obtains no Wikiquote quotes (failure or empty)
- **THEN** the existing `## Frases destacadas` block is preserved unchanged

#### Scenario: missing Referencias uses placement fallback
- **WHEN** a target file has no `## Referencias` section
- **THEN** `## Frases destacadas` is placed before `## Fuentes externas` (or at end if neither exists) and no `## Referencias` section is created

#### Scenario: works are read from frontmatter only
- **WHEN** the body lists works not present in frontmatter `obras`
- **THEN** only frontmatter `obras` are verified, a yellow warning names the discrepancy, and no frontmatter work entry is invented

#### Scenario: enriching a curated profile preserves its free-form frontmatter
- **WHEN** `oc verify --apply` enriches a profile under `_meta/perfiles/` that has no `estado`/`origen` queue fields
- **THEN** the existing frontmatter keys remain present with their values and a `verificacion` key is added, without requiring `PerfilDraft` validation

### Requirement: verification failures MUST degrade per phase and never abort the batch
Verification MUST isolate failures per entity and per phase. It MUST NOT abort the batch because of a network or parse failure.

- Search phase failure (network/timeout/HTTP error/429 exhausted/parse): record `verificado: false`, `razon: verificacion_pendiente` (or `sin_conexion`/`error_api` as applicable); mark affected works `marcado_como: ia_no_verificada`; continue.
- Statements phase failure after a successful search: keep the resolved Q-id and `verificado: true` with the confidence set, and record `obras_no_verificadas: true`; continue.
- Wikipedia or Wikiquote failure: omit that source's citation/quotes; keep Wikidata verification result; continue.

Every failure MUST emit a yellow warning identifying the entity and reason. "No targets" is not an error.

#### Scenario: a network failure during search degrades without aborting
- **WHEN** the Wikidata search request fails due to a connection error
- **THEN** the entity is recorded with `verificado: false` and `razon` indicating the connection failure, affected works are marked `ia_no_verificada`, a yellow warning is emitted, and processing continues to the next entity

#### Scenario: a statements failure after a successful search keeps the Q-id
- **WHEN** search resolves a Q-id but the statements request fails after retries
- **THEN** the result keeps `verificado: true` with the Q-id and sets `obras_no_verificadas: true`, and processing continues

### Requirement: verification responses MUST be cached under _meta/verification_cache
The module MUST cache verification data under `_meta/verification_cache/` using deterministic SHA-256 keys:
- `index.json` maps a query key (`tipo` + normalized name + lang) to `{qid, timestamp, body_hash}` with TTL **7 days**. Only resolved (alta/media) mappings are stored. **Search result lists are NOT cached.**
- `<sha256(qid)>_entity.json` stores the entity/statements payload used for verification with TTL **90 days**.

A cache hit within TTL MUST avoid the corresponding network request. `--refresh` MUST bypass cache for all targets; `--entity <nombre>` MUST bypass/invalidate cache only for the query keys and Q-id payloads of ALL entities matching the filter (per the target-selection requirement). A corrupt or missing cache entry MUST be treated as a miss and MUST NOT abort.

#### Scenario: a fresh Q-id payload cache hit avoids a network request
- **WHEN** a Q-id entity payload exists in cache within 90 days and `--refresh` is not set
- **THEN** the module uses the cached payload and issues no entity/statements HTTP request for that Q-id

#### Scenario: --refresh forces re-fetch
- **WHEN** `oc verify --apply --refresh` runs for an entity with a valid cache entry
- **THEN** the module ignores the cached entry and performs the network requests again

#### Scenario: a corrupt cache entry is treated as a miss
- **WHEN** a cache JSON file is corrupt or unreadable
- **THEN** the module ignores it, performs the request, and continues without error

### Requirement: verification target selection MUST match across entidad, slug and variantes
Target selection for `--entity <filtro>` MUST compare the filter against each target using three sources: the frontmatter `entidad`, the frontmatter `variantes` list, and the file slug (the basename without `.md`, with hyphens as token separators). All comparisons MUST occur after the shared normalization only (`normalizar_autor` for `autor` targets, `slugificar` otherwise); no third normalization is permitted.

A target matches when ANY of the following holds:
- the normalized filter equals the normalized `entidad` (always, regardless of token count);
- the normalized filter equals any normalized `variantes` entry (always);
- the normalized filter equals the normalized slug (slug tokens joined with a single space, always, regardless of token count);
- the filter's token sequence and the slug's token sequence match as ordered subsequences in either direction (filter→slug or slug→filter), PROVIDED that the shorter of the two sequences has at least 2 tokens. Gaps are allowed, order MUST be preserved, and the evaluation MUST happen after shared normalization.

A one-token filter (or one-token slug) MUST NOT match via subsequence; it can match only by equality on some source. Determinism: the same filter and the same target MUST always produce the same verdict.

#### Scenario: short filter matches a longer stored slug (observed Murray case)
- **WHEN** the filter is `Murray Rothbard` and the target is `murray-n-rothbard.md` whose `entidad` is absent or does not normalize to the same string as the filter (e.g. a non-`autor` target whose normalized `entidad`/slug string differs from the autor-normalized filter)
- **THEN** the target is selected because the filter token sequence (`murray`, `rothbard`) is an ordered subsequence of the slug token sequence (`murray`, `n`, `rothbard`) in the filter→slug direction and the shorter side has 2 tokens

#### Scenario: long filter matches a shorter stored slug (Huerta case)
- **WHEN** the filter is `Jesús Huerta de Soto` and the target is `huerta-de-soto.md` with `entidad: Huerta de Soto`
- **THEN** the target is selected because the slug token sequence (`huerta`, `soto`) is an ordered subsequence of the filter token sequence (`jesus`, `huerta`, `soto`) in the slug→filter direction and the shorter side has 2 tokens

#### Scenario: a variantes entry matches when entidad differs
- **WHEN** the filter equals a declared `variantes` entry of the target after shared normalization but does not equal the `entidad`
- **THEN** the target is selected

#### Scenario: a one-token filter does not match by subsequence
- **WHEN** the filter is `Murray` (one token) and the only target slug is `murray-n-rothbard` (three tokens) and no source is exactly equal to `murray`
- **THEN** the target is NOT selected (subsequence is disabled because the shorter side has 1 token) and the selection yields no matches

#### Scenario: reversed order does not match
- **WHEN** the filter is `rothbard murray` and the target slug is `murray-n-rothbard`
- **THEN** the target is NOT selected because no direction preserves the filter/slug token order as an ordered subsequence

#### Scenario: a one-token slug never matches a longer filter by subsequence
- **WHEN** the filter is `Jesus David` and the target slug is `david` and no `entidad`/`variantes` source equals the filter
- **THEN** the target is NOT selected because the slug side has 1 token (subsequence disabled) and no equality holds
