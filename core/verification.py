"""Verificación externa de borradores/perfiles contra Wikidata/Wikipedia/Wikiquote.

Módulo core (sin Rich/Typer/LLM/config.yaml). Usa httpx con cliente inyectable.
Spec: openspec/changes/add-verification-module/specs/core-verification/spec.md
"""

from __future__ import annotations

import hashlib
import json
import re
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Optional

import httpx
import yaml

from core.names import normalizar_autor
from schemas.documento import slugificar
from schemas.perfil import ObraVerificada, PerfilDraft, VerificacionDraft

USER_AGENT = "OpenCurator/1.0 (https://opencurator.net; contact@opencurator.net)"
DEFAULT_TIMEOUT = 10.0
MAX_RETRIES = 3
BACKOFF_BASE = 1.0  # seconds; 1,2,4
RATE_LIMIT_S = 0.1  # <=10 req/s
CACHE_INDEX_TTL_DAYS = 7
CACHE_PAYLOAD_TTL_DAYS = 90

PROPS_AUTOR = ["P569", "P570"]
PROPS_OBRA = ["P50", "P577", "P212", "P957", "P123", "P1476", "P31"]


class VerificationError(RuntimeError):
    """Error de verificación con razón clasificable."""

    def __init__(self, razon: str, mensaje: str = "") -> None:
        super().__init__(mensaje or razon)
        self.razon = razon


@dataclass(frozen=True)
class ResultadoEntidad:
    nombre: str
    tipo: str
    ruta: Path
    verificacion: Optional[VerificacionDraft]
    frases: list[str] = field(default_factory=list)
    fuentes: list[str] = field(default_factory=list)
    aviso: Optional[str] = None
    escrito: bool = False
    accion: str = "sin_cambios"  # verificado|pendiente|ambiguo|no_encontrado|sin_cambios


@dataclass
class InformeVerificacion:
    resultados: list[ResultadoEntidad] = field(default_factory=list)
    avisos: list[str] = field(default_factory=list)

    @property
    def verificados(self) -> int:
        return sum(1 for r in self.resultados if r.accion == "verificado")

    @property
    def pendientes(self) -> int:
        return sum(1 for r in self.resultados if r.accion == "pendiente")


@dataclass(frozen=True)
class EventoProgresoVerificacion:
    """Evento de progreso emitido por verificar_terceros (datos planos, sin Rich)."""

    etapa: str  # "resolviendo" | "aplicando"
    x: int
    y: int
    entidad: str
    obras_k: Optional[int] = None
    obras_n: Optional[int] = None


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _norm_nombre(nombre: str, tipo: str) -> str:
    if tipo == "autor":
        return normalizar_autor(nombre)
    return slugificar(nombre).replace("-", " ").strip()


def _tokens_nombre(nombre: str, tipo: str) -> list[str]:
    """Secuencia de tokens normalizada (normalización compartida por tipo)."""
    norm = _norm_nombre(nombre, tipo)
    return [t for t in norm.split() if t]


def _tokens_slug(stem: str) -> list[str]:
    """Tokens del slug: slugificar (normalización compartida de nombres de fichero) + split por '-'."""
    return [t for t in slugificar(stem).split("-") if t]


def _es_subsecuencia(aguja: list[str], pajar: list[str]) -> bool:
    """True si `aguja` aparece como subsecuencia ordenada dentro de `pajar` (huecos permitidos)."""
    if not aguja:
        return False
    it = iter(pajar)
    return all(tok in it for tok in aguja)


def _coincide_entidad(filtro: str, fm: Optional[dict[str, Any]], stem: str) -> bool:
    """Selector --entity (spec core-verification/cli-layer).

    Fuentes: `entidad`, `variantes`, slug (basename sin .md). Comparación tras
    normalización compartida (`normalizar_autor` autor, `slugificar` resto); sin
    tercera normalización. Match = igualdad exacta en cualquier fuente (sin mínimo
    de tokens) O subsecuencia ordenada bidireccional filtro↔slug SOLO si el lado
    más corto tiene >=2 tokens. Determinista.
    """
    fm = fm or {}
    tipo = str(fm.get("tipo") or "concepto")
    filtro_norm_tipo = _norm_nombre(filtro, tipo)
    filtro_tokens_tipo = [t for t in filtro_norm_tipo.split() if t]
    # tokens del filtro en forma slug (para comparar contra la fuente slug)
    filtro_tokens_slug = _tokens_slug(filtro)
    filtro_raw = filtro.strip().lower()

    # 1) igualdad exacta en entidad
    entidad_val = fm.get("entidad")
    if isinstance(entidad_val, str) and entidad_val.strip():
        if (
            _norm_nombre(entidad_val, tipo) == filtro_norm_tipo
            or entidad_val.strip().lower() == filtro_raw
            or slugificar(entidad_val) == slugificar(filtro)
        ):
            return True

    # 2) igualdad exacta en variantes
    variantes = fm.get("variantes")
    if isinstance(variantes, list):
        for v in variantes:
            if not isinstance(v, str) or not v.strip():
                continue
            if (
                _norm_nombre(v, tipo) == filtro_norm_tipo
                or v.strip().lower() == filtro_raw
                or slugificar(v) == slugificar(filtro)
            ):
                return True

    # 3) slug: igualdad exacta (sin mínimo) o subsecuencia bidireccional (piso >=2 en el lado corto)
    slug_tokens = _tokens_slug(stem)
    slug_norm = " ".join(slug_tokens)

    # igualdad exacta: comparar filtro normalizado por tipo y también por forma slug
    if slug_norm == filtro_norm_tipo or slug_norm == " ".join(filtro_tokens_slug):
        return True
    # igualdad directa raw contra stem (cubre --entity "murray-n-rothbard" literal)
    if stem.strip().lower() == filtro_raw:
        return True
    # igualdad por slug normalizado (cubre --entity en formato slug vs entidad en texto)
    if slugificar(stem) == slugificar(filtro):
        return True

    # subsecuencia bidireccional: probar tokens de filtro normalizados por tipo y por forma slug
    for f_tokens in (filtro_tokens_tipo, filtro_tokens_slug):
        if len(f_tokens) >= 2 and len(slug_tokens) >= 2:
            if _es_subsecuencia(f_tokens, slug_tokens) or _es_subsecuencia(slug_tokens, f_tokens):
                return True

    # Fallback de compatibilidad: cuando no hay entidad declarada, comparar también
    # el stem crudo normalizado como nombre (igualdad) para no perder targets legacy.
    if not isinstance(entidad_val, str) or not entidad_val.strip():
        stem_norm = _norm_nombre(stem, tipo)
        if stem_norm == filtro_norm_tipo:
            return True

    return False


def _clave_indice(tipo: str, nombre: str, lang: str) -> str:
    base = f"{tipo}|{lang}|{_norm_nombre(nombre, tipo)}"
    return hashlib.sha256(base.encode("utf-8")).hexdigest()


def _qid_hash(qid: str) -> str:
    return hashlib.sha256(qid.encode("utf-8")).hexdigest()


def _ensure_cache(base: Path) -> Path:
    cache = base / "_meta" / "verification_cache"
    cache.mkdir(parents=True, exist_ok=True)
    return cache


def _leer_json(ruta: Path) -> Any:
    return json.loads(ruta.read_text(encoding="utf-8"))


def _escribir_json(ruta: Path, data: Any) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _cargar_indice(cache: Path) -> dict:
    ruta = cache / "index.json"
    if not ruta.exists():
        return {"entries": {}}
    try:
        data = _leer_json(ruta)
    except Exception:
        return {"entries": {}}
    if not isinstance(data, dict) or not isinstance(data.get("entries"), dict):
        return {"entries": {}}
    return data


def _guardar_indice(cache: Path, indice: dict) -> None:
    _escribir_json(cache / "index.json", indice)


def _edad_dias(timestamp: str, now: datetime) -> float:
    try:
        ts = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
    except Exception:
        return float("inf")
    if ts.tzinfo is None:
        ts = ts.replace(tzinfo=timezone.utc)
    return (now - ts).total_seconds() / 86400.0


def _payload_fresco(ruta: Path, ttl_dias: int, now: datetime) -> Optional[dict]:
    if not ruta.exists():
        return None
    try:
        data = _leer_json(ruta)
    except Exception:
        return None  # corrupta = miss
    if not isinstance(data, dict):
        return None
    ts = data.get("timestamp")
    if not isinstance(ts, str) or _edad_dias(ts, now) > ttl_dias:
        return None
    return data


class RateLimiter:
    def __init__(self, min_interval_s: float = RATE_LIMIT_S) -> None:
        self.min_interval_s = min_interval_s
        self._last = 0.0

    def wait(self) -> None:
        if self.min_interval_s <= 0:
            return
        now = time.monotonic()
        elapsed = now - self._last
        if elapsed < self.min_interval_s:
            time.sleep(self.min_interval_s - elapsed)
        self._last = time.monotonic()


class ClienteWiki:
    def __init__(
        self,
        *,
        client: Optional[httpx.Client] = None,
        lang: str = "es",
        timeout: float = DEFAULT_TIMEOUT,
        min_interval_s: float = RATE_LIMIT_S,
        max_retries: int = MAX_RETRIES,
        backoff_base: float = BACKOFF_BASE,
        sleeper=time.sleep,
    ) -> None:
        self.lang = lang
        self.client = client or httpx.Client(
            timeout=timeout,
            headers={"User-Agent": USER_AGENT},
            follow_redirects=True,
        )
        self._owns_client = client is None
        self._limiter = RateLimiter(min_interval_s)
        self.max_retries = max_retries
        self.backoff_base = backoff_base
        self._sleep = sleeper
        self.requests_made = 0

    def close(self) -> None:
        if self._owns_client:
            self.client.close()

    def _get(self, url: str, params: dict[str, Any]) -> dict:
        last_exc: Optional[Exception] = None
        for intento in range(self.max_retries):
            self._limiter.wait()
            self.requests_made += 1
            try:
                resp = self.client.get(url, params=params, headers={"User-Agent": USER_AGENT})
            except httpx.RequestError as exc:
                last_exc = exc
                if intento == self.max_retries - 1:
                    raise VerificationError("sin_conexion", str(exc)) from exc
                self._sleep(self.backoff_base * (2**intento))
                continue
            if resp.status_code == 429:
                last_exc = VerificationError("verificacion_pendiente", "HTTP 429")
                if intento == self.max_retries - 1:
                    raise last_exc
                self._sleep(self.backoff_base * (2**intento))
                continue
            if 500 <= resp.status_code < 600:
                last_exc = VerificationError("error_api", f"HTTP {resp.status_code}")
                if intento == self.max_retries - 1:
                    raise last_exc
                self._sleep(self.backoff_base * (2**intento))
                continue
            if resp.status_code >= 400:
                raise VerificationError("error_api", f"HTTP {resp.status_code}")
            try:
                return resp.json()
            except Exception as exc:
                raise VerificationError("error_api", "JSON inválido") from exc
        raise VerificationError("error_api", str(last_exc) if last_exc else "error_api")

    # --- Wikidata ---

    def buscar_wikidata(self, nombre: str, limit: int = 5) -> list[dict[str, Any]]:
        data = self._get(
            "https://www.wikidata.org/w/api.php",
            {
                "action": "wbsearchentities",
                "format": "json",
                "search": nombre,
                "language": self.lang,
                "limit": limit,
                "type": "item",
            },
        )
        res = data.get("search")
        return res if isinstance(res, list) else []

    def entidad_wikidata(self, qid: str) -> dict[str, Any]:
        return self._get(
            f"https://www.wikidata.org/w/rest.php/wikibase/v1/entities/items/{qid}",
            {},
        )

    def statements_wikidata(self, qid: str, prop: str) -> dict[str, Any]:
        return self._get(
            f"https://www.wikidata.org/w/rest.php/wikibase/v1/entities/items/{qid}/statements",
            {"property": prop},
        )

    # --- Wikipedia / Wikiquote ---

    def _page_api(self, dominio: str, titulo: str, extra: dict[str, Any]) -> dict[str, Any]:
        params = {
            "action": "query",
            "format": "json",
            "redirects": 1,
            "titles": titulo,
            **extra,
        }
        return self._get(f"https://{dominio}/w/api.php", params)

    def pagina_wikipedia(self, titulo: str) -> Optional[dict[str, Any]]:
        data = self._page_api(
            f"{self.lang}.wikipedia.org",
            titulo,
            {
                "prop": "extracts|pageimages|info|revisions",
                "rvprop": "timestamp",
                "inprop": "url",
                "exintro": 1,
                "explaintext": 1,
            },
        )
        return _extraer_pagina(data)

    def pagina_wikiquote(self, titulo: str) -> Optional[dict[str, Any]]:
        data = self._page_api(
            f"{self.lang}.wikiquote.org",
            titulo,
            {"prop": "extracts", "explaintext": 1},
        )
        return _extraer_pagina(data)


def _extraer_pagina(data: dict[str, Any]) -> Optional[dict[str, Any]]:
    pages = ((data.get("query") or {}).get("pages") or {})
    if not isinstance(pages, dict):
        return None
    for page in pages.values():
        if not isinstance(page, dict):
            continue
        if page.get("missing") is not None:
            return None
        return page
    return None


def _texto_extracto(page: Optional[dict[str, Any]]) -> str:
    if not page:
        return ""
    extract = page.get("extract")
    return extract if isinstance(extract, str) else ""


def _url_pagina(page: Optional[dict[str, Any]]) -> str | None:
    if not page:
        return None
    url = page.get("fullurl")
    return url if isinstance(url, str) and url else None


def _año_revision(page: Optional[dict[str, Any]], fallback: datetime) -> int:
    revs = (page or {}).get("revisions")
    if isinstance(revs, list) and revs:
        ts = revs[0].get("timestamp") if isinstance(revs[0], dict) else None
        if isinstance(ts, str) and len(ts) >= 4 and ts[:4].isdigit():
            return int(ts[:4])
    return fallback.year


def _valor_tiempo(entidad: dict[str, Any], prop: str) -> Optional[str]:
    # REST v1: statements.{prop}[].value.content.time = "+1806-03-21T00:00:00Z"
    statements = entidad.get("statements") or {}
    grupo = statements.get(prop) or []
    if not isinstance(grupo, list):
        return None
    for st in grupo:
        if not isinstance(st, dict):
            continue
        valor = (((st.get("value") or {}).get("content") or {}).get("time"))
        if isinstance(valor, str):
            m = re.search(r"([+-]?\d{4})", valor)
            if m:
                return m.group(1).lstrip("+")
    return None


def _valores_qid(entidad: dict[str, Any], prop: str) -> list[str]:
    statements = entidad.get("statements") or {}
    grupo = statements.get(prop) or []
    out: list[str] = []
    if not isinstance(grupo, list):
        return out
    for st in grupo:
        if not isinstance(st, dict):
            continue
        content = (st.get("value") or {}).get("content")
        if isinstance(content, str) and content.startswith("Q"):
            out.append(content)
        elif isinstance(content, dict):
            qid = content.get("id") or content.get("value")
            if isinstance(qid, str) and qid.startswith("Q"):
                out.append(qid)
    return out


def _valor_string(entidad: dict[str, Any], prop: str) -> Optional[str]:
    statements = entidad.get("statements") or {}
    grupo = statements.get(prop) or []
    if not isinstance(grupo, list):
        return None
    for st in grupo:
        if not isinstance(st, dict):
            continue
        content = (st.get("value") or {}).get("content")
        if isinstance(content, str):
            return content
        if isinstance(content, dict):
            txt = content.get("text") or content.get("value")
            if isinstance(txt, str):
                return txt
    return None


def _labels_aliases(entidad: dict[str, Any], lang: str) -> list[str]:
    out: list[str] = []
    labels = entidad.get("labels") or {}
    if isinstance(labels, dict):
        lab = labels.get(lang)
        if isinstance(lab, str):
            out.append(lab)
        elif isinstance(lab, dict) and isinstance(lab.get("value"), str):
            out.append(lab["value"])
    aliases = entidad.get("aliases") or {}
    alias_lang = aliases.get(lang)
    if isinstance(alias_lang, list):
        for a in alias_lang:
            if isinstance(a, str):
                out.append(a)
            elif isinstance(a, dict) and isinstance(a.get("value"), str):
                out.append(a["value"])
    return out


def _match_confianza(nombre: str, tipo: str, candidatos: list[dict[str, Any]], entidad: dict[str, Any], lang: str, autor_qid: Optional[str]) -> tuple[str, Optional[str]]:
    """Devuelve (confianza, razon). confianza in alta|media|baja|no_encontrado."""
    if not candidatos:
        return ("no_encontrado", "entidad_no_encontrada_en_wikidata")
    nombre_norm = _norm_nombre(nombre, tipo)
    exactos: list[dict[str, Any]] = []
    parciales: list[dict[str, Any]] = []
    for cand in candidatos:
        label = cand.get("label") or cand.get("display", {}).get("label", {}).get("value") or ""
        aliases = cand.get("aliases") or []
        if isinstance(aliases, dict):
            aliases = []
        formas = [label] + [a for a in aliases if isinstance(a, str)]
        # incluir aliases de entidad solo si ya la tenemos (para el candidato elegido se refina luego)
        formas_norm = [_norm_nombre(str(f), tipo) for f in formas if str(f).strip()]
        if any(f == nombre_norm for f in formas_norm):
            exactos.append(cand)
        elif any(nombre_norm and (nombre_norm in f or f in nombre_norm) for f in formas_norm):
            parciales.append(cand)

    # refinar con aliases completos de la entidad para el caso de 1 candidato
    if len(candidatos) == 1 and not exactos and not parciales:
        for forma in _labels_aliases(entidad, lang):
            fn = _norm_nombre(forma, tipo)
            if fn == nombre_norm:
                exactos = [candidatos[0]]
                break
            if nombre_norm and (nombre_norm in fn or fn in nombre_norm):
                parciales = [candidatos[0]]

    if len(exactos) == 1:
        cand = exactos[0]
        if tipo == "obra":
            if not autor_qid:
                return ("media", "autor_no_resuelto_para_crossref")
            p50 = _valores_qid(entidad, "P50")
            if autor_qid in p50:
                return ("alta", None)
            if p50:
                # mismatch: rechazar este candidato
                return ("no_encontrado", "entidad_no_encontrada_en_wikidata")
            return ("media", "autor_no_resuelto_para_crossref")
        return ("alta", None)
    if len(exactos) > 1:
        return ("baja", "candidatos_ambiguos")
    if len(parciales) == 1:
        if tipo == "obra" and not autor_qid:
            return ("media", "autor_no_resuelto_para_crossref")
        if tipo == "obra" and autor_qid:
            p50 = _valores_qid(entidad, "P50")
            if p50 and autor_qid not in p50:
                return ("no_encontrado", "entidad_no_encontrada_en_wikidata")
            if not p50:
                return ("media", "autor_no_resuelto_para_crossref")
        return ("media", None)
    if len(parciales) > 1 or len(candidatos) > 1:
        return ("baja", "candidatos_ambiguos")
    return ("no_encontrado", "entidad_no_encontrada_en_wikidata")


def _extraer_frases_wikiquote(texto: str, max_frases: int = 5) -> list[str]:
    """Extrae frases citadas de un extracto de Wikiquote (líneas que parecen citas)."""
    if not texto:
        return []
    frases: list[str] = []
    for linea in texto.splitlines():
        s = linea.strip()
        if not s:
            continue
        # saltar encabezados/secciones
        if s.startswith("==") or s.startswith("="):
            continue
        # heurística: líneas sustantivas, no muy cortas, no listas de navegación
        if len(s) < 25:
            continue
        # limpiar marcadores de lista
        s = re.sub(r"^[*\-•\s]+", "", s).strip()
        s = re.sub(r"\s+", " ", s)
        if len(s) < 25:
            continue
        # evitar líneas que son claramente meta
        if s.lower().startswith(("fuente:", "referencia:", "véase", "nota:")):
            continue
        frases.append(s)
        if len(frases) >= max_frases:
            break
    return frases


def _formatear_apa_wikipedia(titulo: str, año: int, url: str) -> str:
    return f"- Wikipedia. ({año}). {titulo}. *Wikipedia*. {url}"


def _formatear_apa_wikiquote(titulo: str, año: int, url: str) -> str:
    return f"- Wikiquote. ({año}). {titulo}. *Wikiquote*. {url}"


def _formatear_apa_wikidata(titulo: str, qid: str, año: int) -> str:
    return f"- Wikidata. ({año}). {titulo}. {qid}. https://www.wikidata.org/wiki/{qid}"


def _bloque_frases(frases: list[str], entidad: str, qid: Optional[str]) -> str:
    suf_qid = f", {qid}" if qid else ""
    lineas = ["## Frases destacadas", ""]
    for f in frases:
        texto = f.replace("\n", " ").strip()
        lineas.append(f'> "{texto}"')
        lineas.append(f"> — {entidad} (Wikiquote{suf_qid})")
        lineas.append("")
    return "\n".join(lineas).rstrip() + "\n"


def _bloque_fuentes(lineas_fuentes: list[str]) -> str:
    return "## Fuentes externas\n\n" + "\n".join(lineas_fuentes).rstrip() + "\n"


def _reemplazar_seccion(cuerpo: str, heading: str, nuevo_bloque: str) -> str:
    """Reemplaza la sección heading (## ...) hasta el siguiente ## o EOF. Idempotente."""
    patron = re.compile(
        rf"(^## {re.escape(heading)}\s*\n)(.*?)(?=^## |\Z)",
        re.MULTILINE | re.DOTALL,
    )
    # nuevo_bloque incluye el heading
    contenido_nuevo = nuevo_bloque
    if not contenido_nuevo.startswith("## "):
        contenido_nuevo = f"## {heading}\n\n{contenido_nuevo.rstrip()}\n"
    if patron.search(cuerpo):
        return patron.sub(contenido_nuevo.rstrip() + "\n\n", cuerpo, count=1).rstrip() + "\n"
    return None  # type: ignore[return-value]


def _tiene_seccion(cuerpo: str, heading: str) -> bool:
    return re.search(rf"^## {re.escape(heading)}\s*$", cuerpo, re.MULTILINE) is not None


def _insertar_antes_de(cuerpo: str, heading_objetivo: str, nuevo_bloque: str) -> str:
    patron = re.compile(rf"^(## {re.escape(heading_objetivo)}\s*)$", re.MULTILINE)
    m = patron.search(cuerpo)
    bloque = nuevo_bloque.rstrip() + "\n\n"
    if not m:
        return cuerpo.rstrip() + "\n\n" + bloque
    return cuerpo[: m.start()] + bloque + cuerpo[m.start():]


def aplicar_enriquecimiento_cuerpo(
    cuerpo: str,
    *,
    frases: list[str],
    entidad: str,
    qid: Optional[str],
    fuentes: list[str],
) -> str:
    """Aplica secciones de verificación al cuerpo. Idempotente y preserva Referencias."""
    resultado = cuerpo
    # Frases destacadas
    if frases:
        bloque = _bloque_frases(frases, entidad, qid)
        if _tiene_seccion(resultado, "Frases destacadas"):
            resultado = _reemplazar_seccion(resultado, "Frases destacadas", bloque)  # type: ignore[assignment]
        else:
            if _tiene_seccion(resultado, "Referencias"):
                resultado = _insertar_antes_de(resultado, "Referencias", bloque)
            elif _tiene_seccion(resultado, "Fuentes externas"):
                resultado = _insertar_antes_de(resultado, "Fuentes externas", bloque)
            else:
                resultado = resultado.rstrip() + "\n\n" + bloque.rstrip() + "\n"
    else:
        # no quotes nuevas: preservar bloque existente (no borrar)
        pass

    # Fuentes externas
    if fuentes:
        bloque_f = _bloque_fuentes(fuentes)
        if _tiene_seccion(resultado, "Fuentes externas"):
            resultado = _reemplazar_seccion(resultado, "Fuentes externas", bloque_f)  # type: ignore[assignment]
        else:
            resultado = resultado.rstrip() + "\n\n" + bloque_f.rstrip() + "\n"

    # asegurar newline final
    if not resultado.endswith("\n"):
        resultado += "\n"
    return resultado


def _extraer_frontmatter_y_cuerpo(texto: str) -> tuple[Optional[dict], str]:
    if not texto.startswith("---"):
        return None, texto
    # encontrar cierre
    m = re.match(r"^---\n(.*?)\n---\n?(.*)$", texto, re.DOTALL)
    if not m:
        return None, texto
    try:
        fm = yaml.safe_load(m.group(1))
    except Exception:
        return None, texto
    if not isinstance(fm, dict):
        return None, texto
    return fm, m.group(2)


def _serializar_frontmatter_dict(fm: dict) -> str:
    return (
        "---\n"
        + yaml.safe_dump(fm, sort_keys=False, allow_unicode=True, default_flow_style=False)
        + "---\n"
    )


def _cuerpo_tiene_obra_mencionada(cuerpo: str, titulo: str) -> bool:
    # Heurística conservadora: título aparece como línea/list item en sección Obras mencionadas
    if not titulo:
        return False
    return titulo.lower() in cuerpo.lower()


def _obras_mencionadas_en_cuerpo(cuerpo: str) -> list[str]:
    """Extrae títulos mencionados en '## Obras mencionadas' como bullets '- ...'."""
    m = re.search(r"^## Obras mencionadas\s*\n(.*?)(?=^## |\Z)", cuerpo, re.MULTILINE | re.DOTALL)
    if not m:
        return []
    titulos: list[str] = []
    for linea in m.group(1).splitlines():
        s = linea.strip()
        if s.startswith("- "):
            # quitar '**' y autor tras ' — '
            t = s[2:].strip()
            t = re.sub(r"^\*\*(.+?)\*\*$", r"\1", t)
            t = t.split(" — ")[0].strip()
            t = t.strip("*").strip()
            if t:
                titulos.append(t)
    return titulos


def _listar_targets(base: Path, entidad_filtro: Optional[str]) -> list[Path]:
    drafts = sorted((base / "_meta" / "queue_drafts").glob("*.md")) if (base / "_meta" / "queue_drafts").is_dir() else []
    perfiles = sorted((base / "_meta" / "perfiles").glob("*.md")) if (base / "_meta" / "perfiles").is_dir() else []
    targets = drafts + perfiles
    if not entidad_filtro:
        return targets
    filtrados: list[Path] = []
    for p in targets:
        fm, _ = _extraer_frontmatter_y_cuerpo(p.read_text(encoding="utf-8"))
        if _coincide_entidad(entidad_filtro, fm, p.stem):
            filtrados.append(p)
    return filtrados


def _resolver_entidad(
    cliente: ClienteWiki,
    *,
    nombre: str,
    tipo: str,
    autor_qid: Optional[str],
    cache: Path,
    now: datetime,
    refresh: bool,
    write_cache: bool = True,
) -> tuple[VerificacionDraft, dict[str, Any], list[str]]:
    """Resuelve una entidad. Devuelve (verificacion, info_extra, avisos)."""
    avisos: list[str] = []
    clave = _clave_indice(tipo, nombre, cliente.lang)
    indice = _cargar_indice(cache)
    entrada = (indice.get("entries") or {}).get(clave)
    qid_cache: Optional[str] = None
    payload: Optional[dict] = None

    if not refresh and isinstance(entrada, dict):
        ts = entrada.get("timestamp")
        qid_cache = entrada.get("qid") if isinstance(entrada.get("qid"), str) else None
        if isinstance(ts, str) and _edad_dias(ts, now) <= CACHE_INDEX_TTL_DAYS and qid_cache:
            payload_path = cache / f"{_qid_hash(qid_cache)}_entity.json"
            payload = _payload_fresco(payload_path, CACHE_PAYLOAD_TTL_DAYS, now)
            # si payload falta/corrupto, seguimos pero podremos refetch entidad por qid

    # 1) búsqueda (NUNCA cacheada) a menos que tengamos payload fresco por qid
    candidatos: list[dict[str, Any]] = []
    entidad: dict[str, Any] = {}
    qid: Optional[str] = None

    if payload and qid_cache:
        qid = qid_cache
        entidad = payload.get("entity") or {}
        candidatos = [{"id": qid_cache, "label": nombre}]
    else:
        try:
            candidatos = cliente.buscar_wikidata(nombre)
        except VerificationError as exc:
            ver = VerificacionDraft(
                verificado=False,
                fecha_verificacion=now,
                razon=exc.razon,  # verificacion_pendiente/sin_conexion/error_api
                candidatos_wikidata=[],
            )
            return ver, {"candidatos": [], "qid": None, "wikipedia": None, "wikiquote": None}, avisos

        if not candidatos:
            ver = VerificacionDraft(
                verificado=False,
                fecha_verificacion=now,
                razon="entidad_no_encontrada_en_wikidata",
                candidatos_wikidata=[],
            )
            return ver, {"candidatos": [], "qid": None, "wikipedia": None, "wikiquote": None}, avisos

        # elegir candidato preferido (primer exacto/parcial, si no primero) para fetch entidad
        nombre_norm = _norm_nombre(nombre, tipo)
        elegido = candidatos[0]
        for cand in candidatos:
            label = str(cand.get("label") or "")
            if _norm_nombre(label, tipo) == nombre_norm:
                elegido = cand
                break
        qid = elegido.get("id") if isinstance(elegido.get("id"), str) else None
        if not qid:
            ver = VerificacionDraft(
                verificado=False,
                fecha_verificacion=now,
                razon="entidad_no_encontrada_en_wikidata",
                candidatos_wikidata=[],
            )
            return ver, {"candidatos": candidatos, "qid": None, "wikipedia": None, "wikiquote": None}, avisos

        # fetch entidad + statements (puede fallar tras search OK)
        try:
            entidad = cliente.entidad_wikidata(qid)
            # asegurar statements por REST v1 (props relevantes)
            props = PROPS_AUTOR if tipo == "autor" else PROPS_OBRA
            statements = entidad.setdefault("statements", {})
            if not isinstance(statements, dict):
                statements = {}
                entidad["statements"] = statements
            for prop in props:
                if prop in statements:
                    continue
                try:
                    st = cliente.statements_wikidata(qid, prop)
                    # REST v1 devuelve {"property": {...}, "statements": [...]} (o forma similar)
                    if isinstance(st, dict):
                        # forma REST v1: {"statements": {"P50": [...]}} o {"statements": [...]}
                        raw = st.get("statements")
                        if isinstance(raw, list):
                            statements[prop] = raw
                        elif isinstance(raw, dict) and isinstance(raw.get(prop), list):
                            statements[prop] = raw.get(prop)
                        elif isinstance(st.get(prop), list):
                            statements[prop] = st.get(prop)
                        # si viene vacío, no es error
                    elif isinstance(st, list):
                        statements[prop] = st
                except VerificationError as exc:
                    # 404/no-data para una propiedad no es fallo crítico; red/5xx/429 sí
                    if exc.razon in {"verificacion_pendiente", "sin_conexion"}:
                        ver = VerificacionDraft(
                            wikidata_qid=qid,
                            verificado=True,
                            confianza="media",
                            fecha_verificacion=now,
                            razon=exc.razon,
                            candidatos_wikidata=[],
                            obras_no_verificadas=True,
                        )
                        return ver, {"candidatos": candidatos, "qid": qid, "wikipedia": None, "wikiquote": None, "entity": entidad}, avisos
                    # error_api (p.ej. 404/400) en una propiedad puntual: ignorar, continuar
                    continue
        except VerificationError:
            # search OK pero entidad falló: conservar Q-id, verificado true, obras_no_verificadas
            ver = VerificacionDraft(
                wikidata_qid=qid,
                verificado=True,
                confianza="media",
                fecha_verificacion=now,
                razon="error_api",
                candidatos_wikidata=[],
                obras_no_verificadas=True,
            )
            return ver, {"candidatos": candidatos, "qid": qid, "wikipedia": None, "wikiquote": None, "entity": {}}, avisos

        # guardar payload en cache (sin resultados de búsqueda)
        payload = {
            "qid": qid,
            "timestamp": now.isoformat(),
            "body_hash": hashlib.sha256(json.dumps(entidad, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest(),
            "entity": entidad,
        }
        if write_cache:
            _escribir_json(cache / f"{_qid_hash(qid)}_entity.json", payload)

    # 2) matching
    confianza, razon = _match_confianza(nombre, tipo, candidatos or [{"id": qid, "label": nombre}], entidad, cliente.lang, autor_qid)

    info: dict[str, Any] = {"candidatos": candidatos, "qid": qid, "wikipedia": None, "wikiquote": None, "entity": entidad}

    if confianza == "baja":
        ver = VerificacionDraft(
            verificado=False,
            fecha_verificacion=now,
            razon="candidatos_ambiguos",
            candidatos_wikidata=[c.get("id") for c in (candidatos or []) if isinstance(c.get("id"), str)],
        )
        return ver, info, avisos

    if confianza == "no_encontrado":
        # si era mismatch P50 lo tratamos como no_encontrado/en conflicto
        ver = VerificacionDraft(
            verificado=False,
            fecha_verificacion=now,
            razon=razon or "entidad_no_encontrada_en_wikidata",
            candidatos_wikidata=[],
        )
        return ver, info, avisos

    # alta/media verificado
    ver = VerificacionDraft(
        wikidata_qid=qid,
        verificado=True,
        confianza=confianza,  # type: ignore[arg-type]
        fecha_verificacion=now,
        razon=razon,
        candidatos_wikidata=[],
    )

    # actualizar indice (solo alta/media) — NO cachear búsquedas; guardamos resolucion
    if write_cache:
        indice = _cargar_indice(cache)
        entries = indice.setdefault("entries", {})
        entries[clave] = {
            "qid": qid,
            "timestamp": now.isoformat(),
            "body_hash": (payload or {}).get("body_hash"),
        }
        _guardar_indice(cache, indice)
    return ver, info, avisos


def _enriquecer_fuentes_y_frases(
    cliente: ClienteWiki,
    *,
    nombre: str,
    qid: Optional[str],
    now: datetime,
) -> tuple[list[str], list[str], list[str]]:
    """Devuelve (lineas_apa, frases, avisos). Aislado: fallos no levantan excepción."""
    avisos: list[str] = []
    lineas: list[str] = []
    frases: list[str] = []
    año = now.year

    # Wikipedia
    try:
        page = cliente.pagina_wikipedia(nombre)
        if page:
            titulo = page.get("title") if isinstance(page.get("title"), str) else nombre
            url = _url_pagina(page)
            año = _año_revision(page, now)
            if url:
                lineas.append(_formatear_apa_wikipedia(titulo, año, url))
    except VerificationError as exc:
        avisos.append(f"Wikipedia no disponible para '{nombre}': {exc.razon}")

    # Wikiquote
    try:
        page_q = cliente.pagina_wikiquote(nombre)
        if page_q:
            titulo_q = page_q.get("title") if isinstance(page_q.get("title"), str) else nombre
            url_q = _url_pagina(page_q)
            año_q = _año_revision(page_q, now)
            extracto = _texto_extracto(page_q)
            frases = _extraer_frases_wikiquote(extracto, max_frases=5)
            if url_q:
                lineas.append(_formatear_apa_wikiquote(titulo_q, año_q, url_q))
    except VerificationError as exc:
        avisos.append(f"Wikiquote no disponible para '{nombre}': {exc.razon}")

    # Wikidata line (solo si hay qid)
    if qid:
        lineas.append(_formatear_apa_wikidata(nombre, qid, now.year))

    # ordenar estable: Wikipedia, Wikiquote, Wikidata (ya en ese orden)
    return lineas, frases, avisos


def _verificar_obras(
    cliente: ClienteWiki,
    obras: list[dict[str, Any]],
    *,
    autor_qid: Optional[str],
    cache: Path,
    now: datetime,
    refresh: bool,
    write_cache: bool = True,
    progress: Optional[Callable[[int, int], None]] = None,
) -> tuple[list[ObraVerificada], bool, list[str]]:
    resultados: list[ObraVerificada] = []
    obras_no_verificadas = False
    avisos: list[str] = []
    total = sum(1 for obra in obras if str(obra.get("titulo") or "").strip())
    if progress and total > 0:
        progress(0, total)
    k = 0
    for obra in obras:
        titulo = str(obra.get("titulo") or "").strip()
        if not titulo:
            continue
        try:
            ver, info, _ = _resolver_entidad(
                cliente, nombre=titulo, tipo="obra", autor_qid=autor_qid, cache=cache, now=now, refresh=refresh, write_cache=write_cache
            )
        except VerificationError as exc:
            resultados.append(
                ObraVerificada(titulo=titulo, verificado=False, razon=exc.razon, marcado_como="ia_no_verificada")
            )
            obras_no_verificadas = True
            avisos.append(f"Obra '{titulo}': {exc.razon}")
            k += 1
            if progress:
                progress(k, total)
            continue

        if ver.verificado and ver.wikidata_qid:
            entidad = info.get("entity") or {}
            año = _valor_tiempo(entidad, "P577")
            isbn = _valor_string(entidad, "P212") or _valor_string(entidad, "P957")
            resultados.append(
                ObraVerificada(
                    titulo=titulo,
                    wikidata_qid=ver.wikidata_qid,
                    año=int(año) if año and año.isdigit() else None,
                    isbn=isbn,
                    verificado=True,
                )
            )
        elif ver.razon in {"verificacion_pendiente", "sin_conexion", "error_api"}:
            resultados.append(
                ObraVerificada(titulo=titulo, verificado=False, razon=ver.razon, marcado_como="ia_no_verificada")
            )
            obras_no_verificadas = True
        else:
            resultados.append(
                ObraVerificada(titulo=titulo, verificado=False, razon=ver.razon or "entidad_no_encontrada_en_wikidata")
            )
            if ver.razon in {"verificacion_pendiente", "sin_conexion", "error_api"}:
                obras_no_verificadas = True
        k += 1
        if progress:
            progress(k, total)
    return resultados, obras_no_verificadas, avisos


def _aplicar_a_archivo(
    ruta: Path,
    *,
    verificacion: VerificacionDraft,
    frases: list[str],
    fuentes: list[str],
    ahora: datetime,
) -> tuple[str, str]:
    """Devuelve (nuevo_contenido, aviso_o_vacio). No escribe a disco."""
    texto = ruta.read_text(encoding="utf-8")
    fm, cuerpo = _extraer_frontmatter_y_cuerpo(texto)
    if fm is None:
        # sin frontmatter: no tocar
        return texto, f"{ruta.name}: sin frontmatter YAML, omitido"

    tipo = fm.get("tipo") or "concepto"
    nombre = fm.get("entidad") or ruta.stem
    aviso = ""

    # fuente de verdad obras: comparar cuerpo vs frontmatter
    obras_fm = fm.get("obras") or []
    titulos_fm = {str(o.get("titulo", "")).strip().lower() for o in obras_fm if isinstance(o, dict)}
    mencionadas = _obras_mencionadas_en_cuerpo(cuerpo)
    extras = [t for t in mencionadas if t.strip().lower() not in titulos_fm]
    if extras:
        aviso = f"{ruta.name}: obras en cuerpo no presentes en frontmatter: {', '.join(extras)}"

    # dos vías
    en_drafts = "_meta/queue_drafts" in ruta.as_posix() or "/queue_drafts/" in ruta.as_posix()
    if en_drafts:
        # validar con PerfilDraft
        datos = dict(fm)
        datos["verificacion"] = verificacion.model_dump(exclude_none=True, mode="json")
        draft = PerfilDraft.model_validate(datos)
        nuevo_cuerpo = aplicar_enriquecimiento_cuerpo(
            cuerpo.lstrip("\n"), frases=frases, entidad=str(draft.entidad), qid=verificacion.wikidata_qid, fuentes=fuentes
        )
        nuevo = draft.to_frontmatter() + "\n" + nuevo_cuerpo
        return nuevo, aviso
    else:
        # perfil libre: insertar/reemplazar solo clave verificacion
        fm_nuevo = dict(fm)
        fm_nuevo["verificacion"] = verificacion.model_dump(exclude_none=True, mode="json")
        nuevo_cuerpo = aplicar_enriquecimiento_cuerpo(
            cuerpo.lstrip("\n"), frases=frases, entidad=str(nombre), qid=verificacion.wikidata_qid, fuentes=fuentes
        )
        nuevo = _serializar_frontmatter_dict(fm_nuevo) + "\n" + nuevo_cuerpo
        return nuevo, aviso


def verificar_terceros(
    base: Path,
    *,
    aplicar: bool = False,
    refresh: bool = False,
    entidad: Optional[str] = None,
    lang: str = "es",
    client: Optional[httpx.Client] = None,
    now: Optional[datetime] = None,
    min_interval_s: float = RATE_LIMIT_S,
    progress_hook: Optional[Callable[[EventoProgresoVerificacion], None]] = None,
) -> InformeVerificacion:
    """Verifica borradores/perfiles contra Wikidata/Wikipedia/Wikiquote.

    - `aplicar=False` (default): dry-run, no escribe nada.
    - `aplicar=True`: escribe frontmatter+secciones enriquecidas.
    - Opera SOLO sobre `_meta/queue_drafts/*.md` y `_meta/perfiles/*.md`.
    - Nunca llama al LLM.
    """
    if lang != "es":
        raise ValueError("Solo se soporta --lang es en esta versión.")
    ahora = now or _utc_now()
    base = Path(base)
    cache = _ensure_cache(base)
    targets = _listar_targets(base, entidad)
    informe = InformeVerificacion()

    if not targets:
        return informe

    if entidad and len(targets) > 1:
        nombres = ", ".join(p.name for p in targets)
        informe.avisos.append(
            f"⚠️ El filtro '{entidad}' matchea {len(targets)} archivos: {nombres}"
        )

    cliente = ClienteWiki(client=client, lang=lang, min_interval_s=min_interval_s)
    try:
        # --- Pass 1: autores y conceptos ---
        mapa_autor_qid: dict[str, str] = {}
        # sembrar mapa desde cache de index para autores ya conocidos (alta/media)
        indice = _cargar_indice(cache)
        for key, entry in (indice.get("entries") or {}).items():
            # las claves son hash(tipo|lang|norm); no podemos invertir, pero podemos
            # rellenar bajo demanda desde targets + cache. Semillado simple: se hace al resolver.
            pass

        # recolectar metas
        metas: list[dict[str, Any]] = []
        for ruta in targets:
            texto = ruta.read_text(encoding="utf-8")
            fm, cuerpo = _extraer_frontmatter_y_cuerpo(texto)
            if fm is None:
                informe.avisos.append(f"{ruta.name}: sin frontmatter YAML, omitido")
                continue
            tipo = str(fm.get("tipo") or "concepto")
            nombre = str(fm.get("entidad") or ruta.stem)
            metas.append({"ruta": ruta, "fm": fm, "cuerpo": cuerpo, "tipo": tipo, "nombre": nombre})

        # Progreso: Y = archivos procesables (tipo reconocido)
        metas_procesables = [m for m in metas if m["tipo"] in ("autor", "obra", "concepto")]
        total_y = len(metas_procesables)

        def _emit(etapa: str, x: int, nombre_ev: str, obras_k: Optional[int] = None, obras_n: Optional[int] = None) -> None:
            if progress_hook is None or total_y == 0:
                return
            progress_hook(
                EventoProgresoVerificacion(
                    etapa=etapa, x=x, y=total_y, entidad=nombre_ev, obras_k=obras_k, obras_n=obras_n
                )
            )

        # Pass 1
        resultados_pass1: dict[Path, tuple[VerificacionDraft, dict[str, Any], list[str]]] = {}
        resueltos = 0
        for m in metas:
            if m["tipo"] not in ("autor", "concepto"):
                continue
            if refresh and entidad is None:
                # --refresh global: invalidar indice de esta entidad (solo entrada, no payload por qid compartible)
                idx = _cargar_indice(cache)
                idx.setdefault("entries", {}).pop(_clave_indice(m["tipo"], m["nombre"], lang), None)
                _guardar_indice(cache, idx)
            elif refresh and entidad is not None:
                idx = _cargar_indice(cache)
                idx.setdefault("entries", {}).pop(_clave_indice(m["tipo"], m["nombre"], lang), None)
                _guardar_indice(cache, idx)
            try:
                ver, info, avisos = _resolver_entidad(
                    cliente, nombre=m["nombre"], tipo=m["tipo"], autor_qid=None, cache=cache, now=ahora, refresh=refresh, write_cache=aplicar
                )
            except VerificationError as exc:
                ver = VerificacionDraft(verificado=False, fecha_verificacion=ahora, razon=exc.razon)
                info, avisos = {"qid": None}, []
            resultados_pass1[m["ruta"]] = (ver, info, avisos)
            if ver.verificado and ver.wikidata_qid and ver.confianza in ("alta", "media") and m["tipo"] == "autor":
                mapa_autor_qid[_norm_nombre(m["nombre"], "autor")] = ver.wikidata_qid
            # también sembrar desde cache existente si ya estaba
            if m["tipo"] == "autor":
                idx = _cargar_indice(cache)
                e = (idx.get("entries") or {}).get(_clave_indice("autor", m["nombre"], lang))
                if isinstance(e, dict) and isinstance(e.get("qid"), str) and _norm_nombre(m["nombre"], "autor") not in mapa_autor_qid:
                    # solo si no refresh forzado de esta entidad fallida; aceptamos como semilla
                    payload_p = cache / f"{_qid_hash(e['qid'])}_entity.json"
                    pay = _payload_fresco(payload_p, CACHE_PAYLOAD_TTL_DAYS, ahora)
                    if pay and not refresh:
                        mapa_autor_qid[_norm_nombre(m["nombre"], "autor")] = e["qid"]
            resueltos += 1
            _emit("resolviendo", resueltos, m["nombre"])

        # Pass 2: obras
        resultados_pass2: dict[Path, tuple[VerificacionDraft, dict[str, Any], list[str]]] = {}
        for m in metas:
            if m["tipo"] != "obra":
                continue
            autor_nombre = m["fm"].get("autor")
            autor_qid = None
            if isinstance(autor_nombre, str) and autor_nombre.strip():
                autor_qid = mapa_autor_qid.get(_norm_nombre(autor_nombre, "autor"))
                if autor_qid is None and not refresh:
                    # intentar desde cache por nombre de autor
                    idx = _cargar_indice(cache)
                    e = (idx.get("entries") or {}).get(_clave_indice("autor", autor_nombre, lang))
                    if isinstance(e, dict) and isinstance(e.get("qid"), str):
                        payload_p = cache / f"{_qid_hash(e['qid'])}_entity.json"
                        pay = _payload_fresco(payload_p, CACHE_PAYLOAD_TTL_DAYS, ahora)
                        if pay:
                            autor_qid = e["qid"]
                            mapa_autor_qid[_norm_nombre(autor_nombre, "autor")] = autor_qid
            if refresh:
                idx = _cargar_indice(cache)
                idx.setdefault("entries", {}).pop(_clave_indice(m["tipo"], m["nombre"], lang), None)
                _guardar_indice(cache, idx)
            try:
                ver, info, avisos = _resolver_entidad(
                    cliente, nombre=m["nombre"], tipo="obra", autor_qid=autor_qid, cache=cache, now=ahora, refresh=refresh, write_cache=aplicar
                )
            except VerificationError as exc:
                ver = VerificacionDraft(verificado=False, fecha_verificacion=ahora, razon=exc.razon)
                info, avisos = {"qid": None}, []

            # si statements faltan después de search OK lo marcamos como verificado con obras_no_verificadas
            # (caso entidad obra: verificamos la obra misma; sus "obras" anidadas no aplican)
            resultados_pass2[m["ruta"]] = (ver, info, avisos)
            resueltos += 1
            _emit("resolviendo", resueltos, m["nombre"])

        # Aplicar resultados y enriquecer
        aplicados = 0
        for m in metas:
            ruta = m["ruta"]
            tipo = m["tipo"]
            nombre = m["nombre"]
            fm = m["fm"]
            cuerpo = m["cuerpo"]
            if tipo in ("autor", "concepto"):
                ver, info, avisos_ent = resultados_pass1.get(ruta, (None, {}, []))
            else:
                ver, info, avisos_ent = resultados_pass2.get(ruta, (None, {}, []))
            if ver is None:
                continue
            aplicados += 1
            for a in avisos_ent:
                informe.avisos.append(f"{nombre}: {a}")

            # verificar obras listadas en frontmatter (fuente de verdad)
            obras_fm = fm.get("obras") or []
            obras_verificadas: list[ObraVerificada] = []
            obras_no_verificadas = False
            avisos_obras: list[str] = []
            lista_obras: list[dict[str, Any]] = []
            if isinstance(obras_fm, list) and obras_fm:
                lista_obras = [o for o in obras_fm if isinstance(o, dict) and str(o.get("titulo", "")).strip()]
            if lista_obras:
                def _progreso_obra(k: int, n: int, *, _nombre: str = nombre, _x: int = aplicados) -> None:
                    _emit("aplicando", _x, _nombre, obras_k=k, obras_n=n)

                autor_qid_para_obras = None
                if tipo == "autor" and ver.wikidata_qid:
                    autor_qid_para_obras = ver.wikidata_qid
                elif tipo == "obra":
                    # autor del frontmatter
                    autor_nombre = fm.get("autor")
                    if isinstance(autor_nombre, str):
                        autor_qid_para_obras = mapa_autor_qid.get(_norm_nombre(autor_nombre, "autor"))
                obras_verificadas, obras_no_verificadas, avisos_obras = _verificar_obras(
                    cliente, lista_obras, autor_qid=autor_qid_para_obras, cache=cache, now=ahora, refresh=refresh, write_cache=aplicar, progress=_progreso_obra
                )
            else:
                _emit("aplicando", aplicados, nombre)
            for a in avisos_obras:
                informe.avisos.append(f"{nombre}: {a}")

            if obras_verificadas:
                ver = ver.model_copy(update={"obras": obras_verificadas, "obras_no_verificadas": obras_no_verificadas or ver.obras_no_verificadas})

            # fuentes + frases (aisladas)
            fuentes: list[str] = []
            frases: list[str] = []
            if ver.verificado and ver.wikidata_qid:
                fuentes, frases, avisos_ff = _enriquecer_fuentes_y_frases(cliente, nombre=nombre, qid=ver.wikidata_qid, now=ahora)
                for a in avisos_ff:
                    informe.avisos.append(a)

            accion = "verificado" if ver.verificado else ("ambiguo" if ver.razon == "candidatos_ambiguos" else ("no_encontrado" if ver.razon == "entidad_no_encontrada_en_wikidata" else "pendiente"))

            nuevo, aviso = _aplicar_a_archivo(ruta, verificacion=ver, frases=frases, fuentes=fuentes, ahora=ahora)
            if aviso:
                informe.avisos.append(aviso)

            escrito = False
            if aplicar:
                if nuevo != ruta.read_text(encoding="utf-8"):
                    ruta.write_text(nuevo, encoding="utf-8")
                    escrito = True
            informe.resultados.append(
                ResultadoEntidad(
                    nombre=nombre,
                    tipo=tipo,
                    ruta=ruta,
                    verificacion=ver,
                    frases=frases,
                    fuentes=fuentes,
                    aviso=aviso or None,
                    escrito=escrito,
                    accion=accion,
                )
            )

        return informe
    finally:
        cliente.close()
