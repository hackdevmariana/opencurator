## 1. Spec (FASE 1 - no implementar hasta aprobación)

- [x] 1.1 Revisar specs base afectadas: `perfil-schema` (header exacto), `cli-layer` (convenciones), `core-generation` (enrich-profiles posee `## Referencias`), y restricciones AGENTS (core sin LLM/Rich/config, byte-stability).
- [x] 1.2 Redactar delta ADDED `core-verification` (7 requisitos: resolución Wikidata sin LLM, matching determinista, Wikiquote atribuido, citas APA, enriquecimiento sin tocar Referencias, fallback por fases, caché).
- [x] 1.3 Redactar delta MODIFIED `perfil-schema` (header exacto `PerfilDraft MUST validate draft profile frontmatter with a closed schema` + modelos `VerificacionDraft`/`ObraVerificada` opcionales).
- [x] 1.4 Redactar delta ADDED `cli-layer` (`oc verify` dry-run/apply/refresh/entity, sin LLM, exit codes AGENTS).
- [x] 1.5 Validar: `openspec validate add-verification-module --strict`.

## 2. Implementación core + schema (FASE 2 - tras aprobación)

- [ ] 2.1 Modelos Pydantic `ObraVerificada` y `VerificacionDraft` (`extra="forbid"`) y campo opcional `verificacion` en `PerfilDraft`; tests de schema (válido aceptado, campo desconocido rechazado, `verificado` requerido, `verificacion=None` omitido en serialización). Confirmar que drafts de queue quedan byte-idénticos; corregir en este mismo task cualquier test que asuma la clave presente en drafts no verificados.
- [ ] 2.2 Cliente httpx inyectable (`client: Optional[httpx.Client]`) con User-Agent fijo, rate limit <=10 req/s (intervalo mínimo configurable en tests), timeout explícito y backoff exponencial en 429 (1s,2s,4s; máx 3 intentos). Sin dependencias nuevas.
- [ ] 2.3 Búsqueda Wikidata (Action API `wbsearchentities`) y lectura de entidad/statements (REST v1). Extracción determinista de P50/P569/P570/P577/P212/P957/P123/P1476/P31. Nunca cachear resultados de búsqueda.
- [ ] 2.4 Orden de procesamiento en dos pasadas (Pass 1 autores/conceptos → mapa nombre_normalizado→qid; Pass 2 obras usa el mapa para P50). Matching determinista (alta/media/baja/no-encontrado) con normalización compartida `normalizar_autor`/`slugificar`; obra con autor no resuelto → máx. `media` + `razon: autor_no_resuelto_para_crossref` (nunca `alta`); `candidatos_wikidata` en baja.
- [ ] 2.5 Fuente de verdad de obras = solo frontmatter (`PerfilDraft.obras` / clave `obras`), nunca el cuerpo; emitir aviso amarillo si el cuerpo menciona obras ausentes del frontmatter.
- [ ] 2.6 Wikipedia (extract + URL canónica + año de revisión) y Wikiquote (extracto, <=5 frases, atribución con Q-id). Formatos APA según spec.
- [ ] 2.7 Caché `_meta/verification_cache/` (index.json query→qid TTL 7d + payload por Q-id TTL 90d, `body_hash`, `--refresh`, `--entity`; caché corrupta = miss).
- [ ] 2.8 Transform de enriquecimiento: inserta `## Frases destacadas` antes de `## Referencias` y `## Fuentes externas` al final; fallback de placement si falta `## Referencias` (antes de `## Fuentes externas` o al final); replace-or-append idempotente; re-run sin citas nuevas conserva `## Frases destacadas` previo; `## Referencias` y resto del cuerpo byte-idénticos; no modifica `estado`/`origen`/`entidad`. Vía `PerfilDraft` para drafts; vía inserción textual de bloque para perfiles libres.
- [ ] 2.9 Fallback por fases (search falla → `verificacion_pendiente`/razón, obras `ia_no_verificada`; statements falla tras search OK → `verificado:true` + `obras_no_verificadas:true`); aislamiento por entidad; avisos amarillos; sin excepción al batch.
- [ ] 2.10 Tests core (`tests/core/test_verification_core.py`) cubriendo el test plan del design (matching, two-pass P50 con qid de Pass 1, autor no resuelto→media, fuente de verdad frontmatter, fallback, backoff, UA, rate limit, cache, idempotencia, placement fallback, preservación de Frases destacadas sin quotes, Referencias byte-idéntico, serialización sin `verificacion: null`, cero LLM).

## 3. Implementación CLI (FASE 3 - tras aprobación)

- [ ] 3.1 Comando `oc verify` en `cli/main.py` (thin): default dry-run (reporte, no escribe), `--apply` persiste, `--refresh`, `--entity <nombre>`, `--lang es` (default; cualquier otro valor → error rojo exit 2). Sin LLM. Exit codes AGENTS (0 éxito/sin targets, 2 proyecto no inicializado / lang inválido).
- [ ] 3.2 Tests CLI (`tests/cli/test_verify_cli.py`): dry-run no escribe; apply escribe frontmatter+secciones; refresh/entity; proy. no inicializado exit 2; sin targets amarillo exit 0; fallo red → amarillo exit 0 + frontmatter pendiente; `--lang xx` → error rojo exit 2.
- [ ] 3.3 Regenerar `docs/commands.md` (`python scripts/generate_docs.py`).
- [ ] 3.4 Ejecutar `.venv/bin/python -m pytest tests/ -q` en verde.

## 4. Verificación

- [ ] 4.1 `openspec validate add-verification-module --strict` pasa.
- [ ] 4.2 `pytest tests/ -q` sin regresiones.
- [ ] 4.3 Sin cambios en `pyproject.toml`, `core/queue.py`, prompts/LLM, `mcp_server/`; `## Referencias` no modificado por verify.

## Acceptance Criteria

- [x] AC1 (spec): deltas `core-verification`/`perfil-schema`/`cli-layer` validan con `--strict`.
- [ ] AC2 (matching): alta/media/baja/no-encontrado deterministas; baja guarda `candidatos_wikidata` y no adjunta Q-id único; obra con autor no resuelto → máx. `media` + `autor_no_resuelto_para_crossref`.
- [ ] AC3 (two-pass): Pass 1 autores/conceptos alimenta el mapa Q-id; Pass 2 obras cruza P50 con ese mapa (test same-run).
- [ ] AC4 (fallback): search falla → `verificado:false` con razón pendiente/sin_conexion y obras `ia_no_verificada`; statements falla tras search OK → `verificado:true` + `obras_no_verificadas:true`; batch no aborta.
- [ ] AC5 (red): UA en toda request, <=10 req/s, backoff 429 (máx 3) y degradación.
- [ ] AC6 (integridad): `## Referencias` byte-idéntico; secciones nuevas idempotentes; `estado`/`origen`/`entidad` intactos; re-run sin quotes preserva `## Frases destacadas`.
- [ ] AC7 (fuente de verdad): obras verificadas solo desde frontmatter; mismatch cuerpo/frontmatter avisa y no inventa.
- [ ] AC8 (sin LLM y sin writes en dry-run): `oc verify` no invoca LLM; dry-run no escribe; `--apply` persiste.
- [ ] AC9 (CLI): proyecto no inicializado exit 2; sin targets amarillo exit 0; `--lang` distinto de `es` → exit 2.
- [ ] AC10 (calidad): `pytest tests/ -q` verde, sin dependencias nuevas; drafts de queue byte-idénticos (`verificacion=None` omitido).

## 1b. Spec fix `--entity` (fold, FASE 1)

- [x] 1b.1 Escribir reglas multi-fuente (entidad/variantes/slug, subsecuencia bidireccional con piso >=2 en el lado corto, igualdad sin mínimo) en `specs/core-verification/spec.md` + 6 escenarios.
- [x] 1b.2 Actualizar cláusula `--entity` y escenarios en `specs/cli-layer/spec.md` (N>1 → todos + aviso amarillo en dry-run y --apply; N=0 amarillo exit 0; posicional = alias de --entity).
- [x] 1b.3 Actualizar cláusula de caché (`--entity` invalida todas las entidades matcheadas) en `specs/core-verification/spec.md`.
- [x] 1b.4 Añadir sección `Entity selection: --entity fuzzy matching` + decisiones 13-15 en `design.md`; decisiones 13-15 + nota de deprecación del posicional en `proposal.md`.
- [x] 1b.5 Validar `openspec validate add-verification-module --strict`.

## 2b. Implementación fix `--entity` (FASE 2 - tras aprobación)

- [x] 2b.1 Reescribir `_listar_targets` en `core/verification.py`: fuentes entidad/variantes/slug, subsecuencia bidireccional con piso >=2 en el lado corto, igualdad sin mínimo; sin tercera normalización.
- [x] 2b.2 Aviso amarillo N>1 (dry-run y --apply) con filtro, conteo y nombres; N=0 mantiene amarillo exit 0.
- [x] 2b.3 Tests core (`tests/core/test_verification_core.py`): trazas de la tabla de design (Murray filtro→slug, Huerta slug→filtro, igualdad entidad, `Murray` 1 token ✗, orden invertido ✗, slug 1 token ✗, igualdad slug 1 token ✓, match por variantes).
- [x] 2b.4 Tests CLI (`tests/cli/test_verify_cli.py`): `--entity` multi-match avisa en ambos modos; posicional como alias; 0 matches amarillo exit 0.
- [x] 2b.5 Regenerar `docs/commands.md`; `pytest tests/ -q` verde.

## Acceptance Criteria (fix --entity)

- [x] AC11 (spec): delta de selección `--entity` (core-verification + cli-layer) valida con `--strict` y cubre ambas direcciones.
- [x] AC12 (selección): matching multi-fuente bidireccional con piso >=2 en el lado corto; igualdad exacta sin mínimo; determinista.
- [x] AC13 (casos reales): `--entity "Murray Rothbard"` selecciona `murray-n-rothbard.md`; `--entity "Jesús Huerta de Soto"` selecciona `huerta-de-soto.md`.
- [x] AC14 (ambigüedad/alias): N>1 → procesa todos + aviso amarillo en dry-run y --apply; N=0 → amarillo exit 0; posicional con flags externos = --entity con el mismo matching.
