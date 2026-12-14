"""Entity profile generation from document mentions.

Spec: openspec/changes/improve-profile-quality/specs/core-generation/spec.md

Pure helpers (no Rich/Typer imports). The only external side effect is the
injected LLM call that writes the profile sections.
"""

from __future__ import annotations

import json
import re
import unicodedata
from dataclasses import dataclass, field
from datetime import datetime
from os.path import relpath
from pathlib import Path
from typing import Callable, Dict, List, Optional, Pattern, Union

import yaml

from core.generation.glossary import (
    _contiene_cjk,
    _limpiar_definicion,
    truncar_contexto,
)
from core.ingestion.llm_provider import LLMProvider
from core.names import PARTICULAS, normalizar_autor
from schemas.documento import DocumentoMetadata, slugificar

PLACEHOLDER = "_(no disponible)_"
SIN_OBRAS = "_(ninguna mencionada en la base de conocimiento)_"
LIMITE_CONTEXTO_PERFIL = 3000

#: Titles that describe a container, not a work, so they never become "obras".
TITULOS_GENERICOS = {
    "título del documento",
    "titulo del documento",
    "introducción",
    "introduccion",
    "prefacio",
    "prólogo",
    "prologo",
    "sin título",
    "untitled",
    "documento",
    "archivo",
}

#: Section key -> (Markdown heading, prompt builder)
SECCIONES = ("resumen", "ideas", "obras")

Secciones = Dict[str, Union[str, List[str], List[Dict[str, str]], None]]

TITULOS_SECCION = {
    "resumen": "## Resumen",
    "ideas": "## Ideas clave / Contribuciones",
    "obras": "## Obras mencionadas",
}

_ETIQUETAS_SECCION = {
    "resumen": "resumen",
    "ideas": "ideas clave",
    "obras": "obras",
}


@dataclass
class Mencion:
    """Mentions of one entity inside a single document."""

    titulo: str
    ruta: Path
    conteo: int
    resumen: Optional[str] = None
    fragmentos: List[str] = field(default_factory=list)


def _normalizar(texto: str) -> str:
    """Lowercase, strip diacritics and collapse whitespace."""
    sin_tildes = "".join(
        caracter
        for caracter in unicodedata.normalize("NFD", texto.lower())
        if unicodedata.category(caracter) != "Mn"
    )
    return " ".join(sin_tildes.split())





def _tokens_autor(normalizado: str) -> set[str]:
    """Name tokens of an already normalized author name."""
    return {token for token in re.split(r"[\s-]+", normalizado) if token}


def _coincide_autor(entidad_norm: str, autor_norm: str) -> bool:
    """True when every entity token appears in the author name."""
    entidad = _tokens_autor(entidad_norm)
    autor = _tokens_autor(autor_norm)
    return bool(entidad) and entidad <= autor


def _es_titulo_valido(titulo: Optional[str]) -> bool:
    """True when ``titulo`` can be a work title (not a generic container)."""
    if not titulo or len(titulo) < 5:
        return False
    return titulo.lower().strip() not in TITULOS_GENERICOS


def _verificar_autoria(
    entidad: str, titulo: str, documentos: List[DocumentoMetadata]
) -> bool:
    """True when ``titulo`` can be a work of ``entidad``.

    A knowledge-base document with the same normalized title decides the
    authorship: it keeps the work when its ``autor`` includes the entity and
    discards it when it does not. Documents without ``autor`` and titles
    absent from the metadata cannot be verified, so the work is kept.
    """
    clave = slugificar(titulo)
    entidad_norm = normalizar_autor(entidad)
    if not clave or not entidad_norm:
        return True
    for doc in documentos:
        if slugificar(doc.titulo) != clave:
            continue
        autores = doc.autor or []
        if not autores:
            return True
        return any(
            _coincide_autor(entidad_norm, normalizar_autor(autor))
            for autor in autores
        )
    return True


def extraer_obras_de_metadatos(
    entidad: str, documentos: List[DocumentoMetadata]
) -> List[str]:
    """Deterministic works of ``entidad`` declared in the document metadata.

    A document's own title counts when the entity appears in its ``autor``; a
    cited source's title counts when the entity appears in the source's
    ``autor``. Names are compared ignoring diacritics, middle initials and
    particles; generic container titles are discarded.
    """
    entidad_norm = normalizar_autor(entidad)
    if not entidad_norm:
        return []

    obras: set[str] = set()
    for doc in documentos:
        if doc.autor and any(
            _coincide_autor(entidad_norm, normalizar_autor(autor))
            for autor in doc.autor
        ):
            if _es_titulo_valido(doc.titulo):
                obras.add(doc.titulo)
        for fuente in doc.fuentes:
            if fuente.autor and any(
                _coincide_autor(entidad_norm, normalizar_autor(autor))
                for autor in fuente.autor
            ):
                if _es_titulo_valido(fuente.titulo):
                    obras.add(fuente.titulo)
    return sorted(obras)


def combinar_obras(
    obras_metadatos: List[str],
    obras_llm: List[str],
    entidad: Optional[str] = None,
    documentos: Optional[List[DocumentoMetadata]] = None,
) -> List[Dict[str, str]]:
    """Merge metadata works (base) with LLM works, without duplicates.

    Duplicates are detected by slug key; on collision the metadata entry wins.
    LLM works are discarded silently when their title is generic; when
    ``entidad`` and ``documentos`` are provided they are also discarded when
    the matching document attributes the work to another author.
    """
    combinadas: List[Dict[str, str]] = []
    vistas: set[str] = set()
    for titulo, origen in (
        *((titulo, "metadatos") for titulo in obras_metadatos),
        *((titulo, "ia") for titulo in obras_llm),
    ):
        if origen == "ia":
            if not _es_titulo_valido(titulo):
                continue
            if entidad is not None and documentos is not None:
                if not _verificar_autoria(entidad, titulo, documentos):
                    continue
        clave = slugificar(titulo)
        if not clave or clave in vistas:
            continue
        vistas.add(clave)
        combinadas.append({"titulo": titulo, "origen": origen})
    return combinadas


MIN_OBRAS_DEDUP = 5
_AVISO_DEDUP = "No se pudieron deduplicar las obras automáticamente."


def prompt_deduplicar_obras(obras: List[Dict[str, str]]) -> str:
    """Prompt asking the LLM which works are translations of the same book."""
    listado = "\n".join(
        f"{indice}. {obra['titulo']}"
        for indice, obra in enumerate(obras, start=1)
    )
    return (
        "Analiza esta lista de obras y detecta cuáles son traducciones del "
        "mismo libro.\n"
        "Devuelve un JSON con pares de duplicados:\n"
        '{"duplicados": [["título1", "título2"], ...]}\n\n'
        "Obras:\n"
        f"{listado}\n\n"
        'Si no hay duplicados, devuelve {"duplicados": []}. '
        "Responde ÚNICAMENTE en español."
    )


def _pares_duplicados(datos: Dict[str, object]) -> List[List[str]]:
    """Validate the ``duplicados`` field of the LLM answer."""
    crudos = datos.get("duplicados")
    if crudos is None:
        raise ValueError("la respuesta no contiene 'duplicados'")
    if not isinstance(crudos, list):
        raise ValueError("'duplicados' debe ser una lista")
    pares: List[List[str]] = []
    for par in crudos:
        if not isinstance(par, list):
            raise ValueError("cada duplicado debe ser una lista de títulos")
        titulos = [str(titulo).strip() for titulo in par if str(titulo).strip()]
        if len(titulos) < 2:
            raise ValueError("cada duplicado debe tener al menos dos títulos")
        pares.append(titulos)
    return pares


def deduplicar_obras(
    obras: List[Dict[str, str]],
    llm: LLMProvider,
    on_aviso: Optional[Callable[[str], None]] = None,
) -> List[Dict[str, str]]:
    """Collapse works the LLM identifies as translations of the same book.

    With fewer than ``MIN_OBRAS_DEDUP`` works the list is returned untouched
    and no LLM call is made. Pairs are treated as a graph (a chain A~B, B~C
    collapses all three); each group keeps the first ``origen: metadatos``
    entry if any, otherwise its first entry, preserving the original order.
    Any LLM or JSON failure leaves the list unchanged and calls ``on_aviso``.
    """
    if len(obras) < MIN_OBRAS_DEDUP:
        return obras

    try:
        respuesta = llm.generar(prompt_deduplicar_obras(obras))
        pares = _pares_duplicados(_parsear_json(respuesta))
    except Exception:  # la deduplicación es cosmética: nunca aborta el perfil
        if on_aviso:
            on_aviso(_AVISO_DEDUP)
        return obras

    if not pares:
        return obras

    padre = list(range(len(obras)))

    def _raiz(indice: int) -> int:
        while padre[indice] != indice:
            padre[indice] = padre[padre[indice]]
            indice = padre[indice]
        return indice

    def _unir(uno: int, otro: int) -> None:
        raiz_uno, raiz_otro = _raiz(uno), _raiz(otro)
        if raiz_uno != raiz_otro:
            padre[raiz_otro] = raiz_uno

    indice_por_slug: Dict[str, int] = {}
    for indice, obra in enumerate(obras):
        clave = slugificar(obra["titulo"])
        if clave:
            indice_por_slug.setdefault(clave, indice)

    for par in pares:
        indices = [indice_por_slug.get(slugificar(titulo)) for titulo in par]
        encontrados = [indice for indice in indices if indice is not None]
        for extra in encontrados[1:]:
            _unir(encontrados[0], extra)

    grupos: Dict[int, List[int]] = {}
    for indice in range(len(obras)):
        grupos.setdefault(_raiz(indice), []).append(indice)

    conservar: set[int] = set()
    for indices in grupos.values():
        metadatos = [
            indice
            for indice in indices
            if obras[indice].get("origen") == "metadatos"
        ]
        conservar.add(metadatos[0] if metadatos else min(indices))

    return [obra for indice, obra in enumerate(obras) if indice in conservar]


_HUECO_AUTOR = (
    r"(?:[\s-]+(?:(?:[a-z]\.?|"
    + "|".join(sorted(PARTICULAS))
    + r")[\s-]+)*)"
)


def _compilar_patron(entidad: str) -> Optional[Pattern[str]]:
    """Word-boundary pattern tolerant to initials, particles and hyphens.

    "Murray Rothbard" matches "Murray N. Rothbard", "Ludwig Mises" matches
    "Ludwig von Mises" and hyphens/spaces are interchangeable between tokens.
    """
    normalizada = normalizar_autor(entidad)
    tokens = [
        re.escape(token) for token in re.split(r"[\s-]+", normalizada) if token
    ]
    if not tokens:
        return None
    return re.compile(r"(?<!\w)" + _HUECO_AUTOR.join(tokens) + r"(?!\w)")


def _leer_cuerpo(ruta: Path) -> str:
    try:
        texto = Path(ruta).read_text(encoding="utf-8")
    except OSError:
        return ""
    partes = texto.split("---", 2)
    return partes[2].strip() if len(partes) == 3 else texto


def _extraer_fragmentos(
    cuerpo: str, patron: Pattern[str], limite: int = 2
) -> List[str]:
    """Up to ``limite`` sentences of ``cuerpo`` containing the entity."""
    frases = re.split(r"(?<=[.!?\n])\s+", cuerpo.strip())
    encontrados: List[str] = []
    for frase in frases:
        frase = " ".join(frase.split())
        if not frase:
            continue
        if patron.search(_normalizar(frase)):
            encontrados.append(frase[:300] + ("…" if len(frase) > 300 else ""))
            if len(encontrados) >= limite:
                break
    return encontrados


def _campos_metadatos(doc: DocumentoMetadata) -> List[str]:
    """Frontmatter strings the spec searches for mentions."""
    campos = [
        doc.titulo,
        doc.resumen or "",
        *doc.tags,
        *doc.conceptos,
        *(doc.autor or []),
        *(fuente.titulo or "" for fuente in doc.fuentes),
    ]
    return [campo for campo in campos if campo]


def buscar_menciones(
    entidad: str, documentos: List[tuple[DocumentoMetadata, Path]]
) -> List[Mencion]:
    """Find and group entity mentions per document.

    Matching is case- and accent-insensitive with word boundaries and tolerant
    to middle initials, particles ("von", "de") and hyphens, and covers the
    frontmatter fields and the body. Results are sorted by mention count
    (descending) and then by title.
    """
    patron = _compilar_patron(entidad)
    if patron is None:
        return []

    menciones: List[Mencion] = []
    for doc, ruta in documentos:
        conteo_metadatos = sum(
            len(patron.findall(_normalizar(campo)))
            for campo in _campos_metadatos(doc)
        )
        cuerpo = _leer_cuerpo(ruta)
        conteo_cuerpo = len(patron.findall(_normalizar(cuerpo)))
        conteo = conteo_metadatos + conteo_cuerpo
        if conteo == 0:
            continue
        menciones.append(
            Mencion(
                titulo=doc.titulo,
                ruta=Path(ruta),
                conteo=conteo,
                resumen=doc.resumen,
                fragmentos=_extraer_fragmentos(cuerpo, patron),
            )
        )

    return sorted(menciones, key=lambda m: (-m.conteo, m.titulo, str(m.ruta)))


def construir_contexto(menciones: List[Mencion]) -> str:
    """Build the LLM context from every document that mentions the entity."""
    bloques: List[str] = []
    for mencion in menciones:
        lineas = [f"Documento: {mencion.titulo}"]
        if mencion.resumen:
            lineas.append(f"Resumen: {mencion.resumen}")
        for fragmento in mencion.fragmentos:
            lineas.append(f"Fragmento: {fragmento}")
        bloques.append("\n".join(lineas))
    return "\n\n".join(bloques)


def prompt_resumen(entidad: str, contexto: str) -> str:
    """Prompt for a 4-5 sentence biographical/intellectual summary."""
    return (
        "Eres un curador de conocimiento. Redacta la introducción de un perfil: "
        f"un resumen biográfico/intelectual de {entidad} basado ÚNICAMENTE en "
        "las menciones encontradas en los documentos.\n"
        f'Entidad: "{entidad}"\n\n'
        "Contexto (documentos donde aparece):\n"
        f"{contexto}\n\n"
        "Incluye SIEMPRE que esté disponible: años de vida, nacionalidad, "
        "escuela de pensamiento, rol principal (economista, filósofo, etc.) y "
        "obras principales mencionadas. Mínimo 4-5 frases. "
        "IMPORTANTE: Responde SOLO con un objeto JSON de la forma "
        '{"resumen": "4 o 5 frases en texto plano"}. Sin claves adicionales, '
        "sin listas y sin inventar datos ausentes del contexto. "
        "Responde ÚNICAMENTE en español. No uses otros idiomas bajo ninguna "
        "circunstancia."
    )


def prompt_ideas(entidad: str, contexto: str) -> str:
    """Prompt for the exhaustive key ideas / main contributions list."""
    return (
        "Eres un curador de conocimiento. Extrae TODAS las ideas clave, "
        f"teorías, conceptos o contribuciones de {entidad} mencionadas en los "
        "documentos.\n"
        f'Entidad: "{entidad}"\n\n'
        "Contexto (documentos donde aparece):\n"
        f"{contexto}\n\n"
        "Usa bullets ESPECÍFICOS, no genéricos. Ejemplo: en lugar de \"ética de "
        "la libertad\", usa \"axioma de no agresión como fundamento ético\". "
        "Mínimo 5-7 bullets. "
        "IMPORTANTE: Responde SOLO con un objeto JSON de la forma "
        '{"ideas": ["idea clave 1", "idea clave 2"]}. Cada idea, una frase '
        "breve en texto plano; sin claves adicionales. No inventes ideas "
        "ausentes del contexto. Responde ÚNICAMENTE en español. No uses "
        "otros idiomas bajo ninguna circunstancia."
    )


def prompt_obras(entidad: str, contexto: str) -> str:
    """Prompt for every work of the entity mentioned in the knowledge base."""
    return (
        "Eres un curador de conocimiento. Lista TODAS las obras (libros, "
        f"artículos, ensayos u otras publicaciones) de {entidad} que aparezcan "
        "mencionadas en los documentos.\n"
        f'Entidad: "{entidad}"\n\n'
        "Contexto (documentos donde aparece):\n"
        f"{contexto}\n\n"
        "Incluye el título completo tal como aparece. Si una obra aparece "
        "múltiples veces, inclúyela solo una vez. Si no estás seguro de si es "
        "una obra de la entidad o de otro autor, inclúyela con la nota "
        '"(¿autoría incierta?)". '
        "IMPORTANTE: Responde SOLO con un objeto JSON de la forma "
        '{"obras": ["título 1", "título 2"]}. Sin claves adicionales. Si el '
        'contexto no menciona ninguna obra, responde {"obras": []}. '
        "Responde ÚNICAMENTE en español. No uses otros idiomas bajo ninguna "
        "circunstancia."
    )


def prompt_perfil_completo(entidad: str, contexto: str) -> str:
    """Quick-mode prompt: all three sections in a single JSON answer."""
    return (
        "Eres un curador de conocimiento. Redacta un perfil rápido con el "
        "resumen, las ideas clave y las obras de la entidad según el "
        "contexto.\n"
        f'Entidad: "{entidad}"\n\n'
        "Contexto (documentos donde aparece):\n"
        f"{contexto}\n\n"
        "El resumen debe ser biográfico/intelectual, de 4-5 frases, e incluir "
        "años de vida, nacionalidad, escuela de pensamiento, rol principal y "
        "obras cuando estén disponibles. Extrae TODAS las ideas clave con "
        "bullets ESPECÍFICOS (mínimo 5-7). Lista TODAS las obras con el título "
        "completo, cada una una sola vez, y añade la nota \"(¿autoría "
        "incierta?)\" si dudas de la autoría. "
        "IMPORTANTE: Responde SOLO con un objeto JSON de la forma "
        '{"resumen": "4 o 5 frases", "ideas": ["idea 1", "idea 2"], '
        '"obras": ["título 1"]}. Si no hay obras responde "obras": []. '
        "Sin claves adicionales y sin inventar datos ausentes del contexto. "
        "Responde ÚNICAMENTE en español. No uses otros idiomas bajo ninguna "
        "circunstancia."
    )


_CONSTRUCTORES = {
    "resumen": prompt_resumen,
    "ideas": prompt_ideas,
    "obras": prompt_obras,
}


def _limpiar_texto(respuesta: str) -> str:
    """Clean a paragraph answer; markup-only output becomes empty."""
    texto = _limpiar_definicion(respuesta)
    lineas: List[str] = []
    for linea in texto.splitlines():
        linea = linea.strip()
        if not linea or linea.startswith("#"):
            continue
        linea = re.sub(r"^[-*•]\s+", "", linea)
        if linea:
            lineas.append(linea)
    limpio = " ".join(lineas).strip()
    if not re.search(r"\w", limpio):
        return ""
    return limpio


def _limpiar_lista(respuesta: str) -> Optional[List[str]]:
    """Parse a bullet/numbered/JSON list answer. None means unusable."""
    texto = respuesta.strip()
    texto = re.sub(r"^```[a-zA-Z]*\s*", "", texto)
    texto = re.sub(r"\s*```$", "", texto).strip()

    if texto[:1] in "[{":
        try:
            datos = json.loads(texto)
        except json.JSONDecodeError:
            datos = None
        if isinstance(datos, list):
            return [str(item).strip() for item in datos if str(item).strip()]
        if isinstance(datos, dict):
            for valor in datos.values():
                if isinstance(valor, list):
                    return [
                        str(item).strip() for item in valor if str(item).strip()
                    ]

    items: List[str] = []
    for linea in _limpiar_definicion(texto).splitlines():
        linea = linea.strip()
        linea = re.sub(r"^[-*•]\s+", "", linea)
        linea = re.sub(r"^\d+[.)]\s+", "", linea)
        if linea and not linea.startswith("#"):
            items.append(linea)
    return items or None


def _validar_idioma(texto: str) -> None:
    """Reject section content written in CJK (same rule as the glossary)."""
    if _contiene_cjk(texto):
        raise ValueError("el contenido contiene caracteres CJK (idioma incorrecto)")


def _seccion_desde_respuesta(
    clave: str, respuesta: Union[str, List[str], None]
) -> Union[str, List[str]]:
    """Validate and clean one section answer; raises when unusable."""
    if clave == "resumen":
        if isinstance(respuesta, list):
            respuesta = " ".join(str(item) for item in respuesta)
        texto = _limpiar_texto(respuesta or "")
        if not texto:
            raise ValueError("la respuesta está vacía")
        _validar_idioma(texto)
        return texto

    if isinstance(respuesta, list):
        items = [str(item).strip() for item in respuesta if str(item).strip()]
    else:
        items = _limpiar_lista(respuesta or "") or []

    if clave == "obras" and not items:
        return SIN_OBRAS
    if not items:
        raise ValueError("la respuesta está vacía")
    for item in items:
        _validar_idioma(item)
    return items


def _parsear_json(respuesta: str) -> Dict[str, object]:
    texto = respuesta.strip()
    texto = re.sub(r"^```[a-zA-Z]*\s*", "", texto)
    texto = re.sub(r"\s*```$", "", texto).strip()
    try:
        datos = json.loads(texto)
    except json.JSONDecodeError as exc:
        raise ValueError("la respuesta no es un objeto JSON válido") from exc
    if not isinstance(datos, dict):
        raise ValueError("la respuesta no es un objeto JSON válido")
    return datos


def _generar_rapido(
    entidad: str,
    contexto: str,
    llm: LLMProvider,
    on_progress: Optional[Callable[[str, bool], None]],
) -> tuple[Secciones, List[str]]:
    """Quick mode: one LLM call producing all three sections."""
    secciones: Secciones = {clave: None for clave in SECCIONES}
    fallos: List[str] = []
    try:
        respuesta = llm.generar(prompt_perfil_completo(entidad, contexto))
        datos = _parsear_json(respuesta)
    except Exception as exc:  # un fallo de la llamada afecta a las tres secciones
        fallos.append(f"perfil rápido: {exc}")
        if on_progress:
            on_progress("rapido", False)
        return secciones, fallos

    for clave in SECCIONES:
        try:
            secciones[clave] = _seccion_desde_respuesta(clave, datos.get(clave))
        except Exception as exc:  # no abortar el perfil por una sección
            secciones[clave] = None
            fallos.append(f"{_ETIQUETAS_SECCION[clave]}: {exc}")

    if on_progress:
        on_progress("rapido", not fallos)
    return secciones, fallos


def _aplicar_obras_metadatos(
    secciones: Secciones,
    obras_metadatos: Optional[List[str]],
    entidad: Optional[str] = None,
    documentos: Optional[List[DocumentoMetadata]] = None,
) -> None:
    """Merge deterministic metadata works into the ``obras`` section."""
    llm_obras = secciones.get("obras")
    es_lista = isinstance(llm_obras, list)
    titulos_llm = [str(item) for item in llm_obras] if es_lista else []
    combinadas = combinar_obras(
        list(obras_metadatos or []), titulos_llm, entidad, documentos
    )
    if combinadas:
        secciones["obras"] = combinadas
    elif es_lista:
        secciones["obras"] = SIN_OBRAS


def _deduplicar_seccion_obras(
    secciones: Secciones,
    llm: LLMProvider,
    on_aviso: Optional[Callable[[str], None]],
) -> None:
    """Collapse translation duplicates in the merged works list."""
    obras = secciones.get("obras")
    if isinstance(obras, list):
        secciones["obras"] = deduplicar_obras(obras, llm, on_aviso)


def generar_secciones(
    entidad: str,
    contexto: str,
    llm: LLMProvider,
    on_progress: Optional[Callable[[str, bool], None]] = None,
    rapido: bool = False,
    obras_metadatos: Optional[List[str]] = None,
    on_aviso: Optional[Callable[[str], None]] = None,
    documentos: Optional[List[DocumentoMetadata]] = None,
) -> tuple[Secciones, List[str]]:
    """Generate the three LLM sections. Returns ``(secciones, fallos)``.

    The context is truncated to at most ``LIMITE_CONTEXTO_PERFIL`` characters
    and reused for every call. A failing section is stored as ``None``
    (rendered as a placeholder) and does not abort the remaining sections.
    ``obras_metadatos`` are merged into the works section as their
    deterministic base and translation duplicates are collapsed afterwards
    (reporting non-fatal issues through ``on_aviso``). When ``documentos`` is
    given, LLM works are cross-checked against their recorded authorship and
    doubtful ones are discarded silently. With ``rapido=True`` a
    single call produces all three sections.
    """
    contexto = truncar_contexto(contexto, limite=LIMITE_CONTEXTO_PERFIL)
    if rapido:
        secciones, fallos = _generar_rapido(entidad, contexto, llm, on_progress)
        _aplicar_obras_metadatos(secciones, obras_metadatos, entidad, documentos)
        _deduplicar_seccion_obras(secciones, llm, on_aviso)
        return secciones, fallos

    secciones: Secciones = {}
    fallos: List[str] = []

    for clave in SECCIONES:
        ok = True
        try:
            respuesta = llm.generar(_CONSTRUCTORES[clave](entidad, contexto))
            secciones[clave] = _seccion_desde_respuesta(clave, respuesta)
        except Exception as exc:  # no abortar el perfil por una sección
            secciones[clave] = None
            fallos.append(f"{_ETIQUETAS_SECCION[clave]}: {exc}")
            ok = False
        if on_progress:
            on_progress(clave, ok)

    _aplicar_obras_metadatos(secciones, obras_metadatos, entidad, documentos)
    _deduplicar_seccion_obras(secciones, llm, on_aviso)
    return secciones, fallos


def _plural_menciones(conteo: int) -> str:
    return f"{conteo} mención" if conteo == 1 else f"{conteo} menciones"


def _enlace(mencion: Mencion, base: Path) -> str:
    titulo = mencion.titulo
    texto = titulo if len(titulo) <= 60 else titulo[:59].rstrip() + "…"
    relativo = Path(relpath(mencion.ruta, start=base)).as_posix()
    return f"- [{texto}]({relativo}) · {_plural_menciones(mencion.conteo)}"


def _render_seccion(contenido: Union[str, List[str], List[Dict[str, str]], None]) -> str:
    if isinstance(contenido, list):
        if not contenido:
            return PLACEHOLDER
        titulos = [
            item["titulo"] if isinstance(item, dict) else str(item)
            for item in contenido
        ]
        return "\n".join(f"- {titulo}" for titulo in titulos)
    return contenido or PLACEHOLDER


def _variantes_previas(base: Path, entidad: str) -> List[str]:
    """Lista ``variantes`` del perfil ya escrito en ``base``, si existe.

    Spec: openspec/changes/2026-12-12-add-author-normalization-rename-pdfs/specs/core-generation/spec.md
    """
    ruta = base / f"{DocumentoMetadata.generar_id(entidad)}.md"
    try:
        contenido = ruta.read_text(encoding="utf-8")
    except OSError:
        return []
    if not contenido.startswith("---"):
        return []
    partes = contenido.split("---", 2)
    if len(partes) < 3:
        return []
    try:
        datos = yaml.safe_load(partes[1])
    except yaml.YAMLError:
        return []
    if not isinstance(datos, dict):
        return []
    crudas = datos.get("variantes")
    if not isinstance(crudas, list):
        return []
    return [
        variante
        for variante in crudas
        if isinstance(variante, str) and variante.strip()
    ]


HONORIFICOS = frozenset(
    {"Jr.", "Sr.", "Dr.", "II", "III", "IV", "Esq.", "PhD", "MD"}
)
"""Sufijos/honoríficos que nunca deben generar una variante suelta."""

_CLAVES_HONORIFICOS = frozenset(
    honorifico.casefold().rstrip(".") for honorifico in HONORIFICOS
)


def _es_honorifico(token: str) -> bool:
    """``True`` si ``token`` es un honorífico bloqueado (case-insensitive, sin punto final)."""
    return token.strip().casefold().rstrip(".") in _CLAVES_HONORIFICOS


def generar_variantes_automaticas(nombre: str) -> List[str]:
    """Mutaciones comunes de un nombre de persona, sin duplicados exactos.

    Aplica las reglas de la spec (nombre canónico, inicial del segundo
    nombre, sin segundo nombre, solo apellido, minúsculas, mayúsculas,
    minúsculas de la variante con inicial y sin partículas), deduplica de
    forma exacta (primera ocurrencia gana) y ordena alfabéticamente con clave
    case-insensitive. Cuando el nombre termina en un honorífico
    (:data:`HONORIFICOS`) no se genera el apellido suelto: se usa el apellido
    compuesto (dos últimos tokens) y las variantes derivadas se calculan sin el
    sufijo; cualquier entrada suelta que sea un honorífico se descarta.

    Spec: openspec/changes/2026-12-13-filter-honorifics-in-variants/specs/core-generation/spec.md
    """
    canonico = " ".join(nombre.split())
    if not canonico:
        return []
    tokens = canonico.split()
    sufijo = _es_honorifico(tokens[-1])

    base = list(tokens[:-1]) if sufijo else list(tokens)
    if base:
        # La coma que precede al sufijo queda pegada al token base.
        base[-1] = base[-1].rstrip(",")

    variantes: List[str] = [canonico]
    if len(base) >= 2:
        inicial = f"{base[0]} {base[1][0]}."
        if len(base) > 2:
            inicial += " " + " ".join(base[2:])
        variantes.append(inicial)
        if len(base) >= 3:
            variantes.append(" ".join([base[0]] + base[2:]))
        variantes.append(inicial.lower())
    if sufijo:
        if len(tokens) >= 3:
            variantes.append(" ".join(tokens[-2:]))
    else:
        variantes.append(tokens[-1])
    variantes.append(canonico.lower())
    variantes.append(canonico.upper())
    sin_particulas = " ".join(
        token for token in base if token.lower() not in PARTICULAS
    )
    if sin_particulas and sin_particulas != canonico:
        variantes.append(sin_particulas)

    vistos: set[str] = set()
    unicas: List[str] = []
    for variante in variantes:
        limpia = variante.strip()
        if not limpia or limpia in vistos or _es_honorifico(limpia):
            continue
        vistos.add(limpia)
        unicas.append(limpia)
    return sorted(unicas, key=str.casefold)


def mergear_variantes(
    existentes: List[str], nuevas: List[str]
) -> List[str]:
    """Une variantes ganando las existentes (dedup case-insensitive).

    Hace ``strip``, descarta entradas vacías o que no sean strings. Una
    entrada de ``nuevas`` se descarta si su forma case-insensitive ya está en
    el resultado; entre las ``nuevas`` solo se eliminan duplicados exactos,
    para que las formas de case generadas automáticamente sobrevivan. Orden:
    existentes primero, después nuevas.

    Spec: openspec/changes/2026-12-13-add-profile-variants-flag/specs/core-generation/spec.md
    """
    resultado: List[str] = []
    claves_existentes: set[str] = set()
    for valor in existentes or []:
        if not isinstance(valor, str):
            continue
        limpia = valor.strip()
        if not limpia:
            continue
        clave = limpia.casefold()
        if clave in claves_existentes:
            continue
        claves_existentes.add(clave)
        resultado.append(limpia)

    agregadas: set[str] = set()
    for valor in nuevas or []:
        if not isinstance(valor, str):
            continue
        limpia = valor.strip()
        if not limpia:
            continue
        if limpia.casefold() in claves_existentes or limpia in agregadas:
            continue
        agregadas.add(limpia)
        resultado.append(limpia)
    return resultado


def _frontmatter(
    entidad: str,
    secciones: Secciones,
    generado_en: datetime,
    variantes: List[str],
) -> str:
    obras = secciones.get("obras")
    datos = {
        "entidad": entidad,
        "generado": generado_en.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "obras": [
            {
                "titulo": obra["titulo"] if isinstance(obra, dict) else str(obra),
                "origen": obra.get("origen", "ia") if isinstance(obra, dict) else "ia",
            }
            for obra in (obras if isinstance(obras, list) else [])
        ],
    }
    if variantes:
        datos["variantes"] = list(variantes)
    cuerpo = yaml.safe_dump(datos, sort_keys=False, allow_unicode=True)
    return f"---\n{cuerpo}---"


def renderizar_markdown(
    entidad: str,
    secciones: Secciones,
    menciones: List[Mencion],
    generado_en: datetime,
    base: Path = Path("_meta") / "perfiles",
    variantes_nuevas: Optional[List[str]] = None,
) -> str:
    """Render the profile as Markdown, with links relative to ``base``.

    A previously written profile in ``base`` keeps its ``variantes`` list;
    ``variantes_nuevas`` are merged into it (case-insensitive dedup, existing
    entries win). ``None`` means "only preserve what is already declared".
    """
    variantes = _variantes_previas(base, entidad)
    if variantes_nuevas is not None:
        variantes = mergear_variantes(variantes, variantes_nuevas)
    lineas: List[str] = [
        _frontmatter(entidad, secciones, generado_en, variantes),
        "",
        f"# Perfil: {entidad}",
        "",
        f"Generado automáticamente el {generado_en.strftime('%Y-%m-%dT%H:%M:%SZ')}",
        "",
    ]
    for clave in SECCIONES:
        lineas.append(TITULOS_SECCION[clave])
        lineas.append("")
        lineas.append(_render_seccion(secciones.get(clave)))
        lineas.append("")

    lineas.append("## Referencias")
    lineas.append("")
    lineas.extend(_enlace(mencion, base) for mencion in menciones)
    return "\n".join(lineas).rstrip() + "\n"
