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
from schemas.documento import DocumentoMetadata

PLACEHOLDER = "_(no disponible)_"
SIN_OBRAS = "_(ninguna mencionada en la base de conocimiento)_"

#: Section key -> (Markdown heading, prompt builder)
SECCIONES = ("resumen", "ideas", "obras")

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


def _compilar_patron(entidad: str) -> Optional[Pattern[str]]:
    """Word-boundary pattern for the normalized entity, or None if empty."""
    normalizada = _normalizar(entidad)
    if not normalizada:
        return None
    tokens = [re.escape(token) for token in normalizada.split()]
    return re.compile(r"(?<!\w)" + r"\s+".join(tokens) + r"(?!\w)")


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

    Matching is case- and accent-insensitive with word boundaries, and covers
    the frontmatter fields and the body. Results are sorted by mention count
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
    """Prompt for a 2-3 sentence biographical/introductory summary."""
    return (
        "Eres un curador de conocimiento. Redacta la introducción de un perfil.\n"
        f'Entidad: "{entidad}"\n\n'
        "Contexto (documentos donde aparece):\n"
        f"{contexto}\n\n"
        "IMPORTANTE: Responde SOLO con un objeto JSON de la forma "
        '{"resumen": "2 o 3 frases en texto plano"}. Sin claves adicionales, '
        "sin listas y sin inventar datos ausentes del contexto. "
        "Responde ÚNICAMENTE en español. No uses otros idiomas bajo ninguna "
        "circunstancia."
    )


def prompt_ideas(entidad: str, contexto: str) -> str:
    """Prompt for the key ideas / main contributions bullet list."""
    return (
        "Eres un curador de conocimiento. Enumera las ideas clave o "
        "contribuciones principales de la entidad según el contexto.\n"
        f'Entidad: "{entidad}"\n\n'
        "Contexto (documentos donde aparece):\n"
        f"{contexto}\n\n"
        "IMPORTANTE: Responde SOLO con un objeto JSON de la forma "
        '{"ideas": ["idea clave 1", "idea clave 2"]}. Cada idea, una frase '
        "breve en texto plano; sin claves adicionales. No inventes ideas "
        "ausentes del contexto. Responde ÚNICAMENTE en español. No uses "
        "otros idiomas bajo ninguna circunstancia."
    )


def prompt_obras(entidad: str, contexto: str) -> str:
    """Prompt for the works mentioned in the knowledge base."""
    return (
        "Eres un curador de conocimiento. Enumera las obras (libros, "
        "artículos, ensayos u otras publicaciones) de la entidad mencionadas "
        "en el contexto.\n"
        f'Entidad: "{entidad}"\n\n'
        "Contexto (documentos donde aparece):\n"
        f"{contexto}\n\n"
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
        "resumen, las ideas clave y las obras de la entidad según el contexto.\n"
        f'Entidad: "{entidad}"\n\n'
        "Contexto (documentos donde aparece):\n"
        f"{contexto}\n\n"
        "IMPORTANTE: Responde SOLO con un objeto JSON de la forma "
        '{"resumen": "2 o 3 frases", "ideas": ["idea 1", "idea 2"], '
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
) -> tuple[Dict[str, Union[str, List[str], None]], List[str]]:
    """Quick mode: one LLM call producing all three sections."""
    secciones: Dict[str, Union[str, List[str], None]] = {clave: None for clave in SECCIONES}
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


def generar_secciones(
    entidad: str,
    contexto: str,
    llm: LLMProvider,
    on_progress: Optional[Callable[[str, bool], None]] = None,
    rapido: bool = False,
) -> tuple[Dict[str, Union[str, List[str], None]], List[str]]:
    """Generate the three LLM sections. Returns ``(secciones, fallos)``.

    The context is truncated to at most 2000 characters and reused for every
    call. A failing section is stored as ``None`` (rendered as a placeholder)
    and does not abort the remaining sections. With ``rapido=True`` a single
    call produces all three sections.
    """
    contexto = truncar_contexto(contexto)
    if rapido:
        return _generar_rapido(entidad, contexto, llm, on_progress)

    secciones: Dict[str, Union[str, List[str], None]] = {}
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

    return secciones, fallos


def _plural_menciones(conteo: int) -> str:
    return f"{conteo} mención" if conteo == 1 else f"{conteo} menciones"


def _enlace(mencion: Mencion, base: Path) -> str:
    titulo = mencion.titulo
    texto = titulo if len(titulo) <= 60 else titulo[:59].rstrip() + "…"
    relativo = Path(relpath(mencion.ruta, start=base)).as_posix()
    return f"- [{texto}]({relativo}) · {_plural_menciones(mencion.conteo)}"


def _render_seccion(contenido: Union[str, List[str], None]) -> str:
    if isinstance(contenido, list):
        if not contenido:
            return PLACEHOLDER
        return "\n".join(f"- {item}" for item in contenido)
    return contenido or PLACEHOLDER


def _frontmatter(
    entidad: str,
    secciones: Dict[str, Union[str, List[str], None]],
    generado_en: datetime,
) -> str:
    obras = secciones.get("obras")
    datos = {
        "entidad": entidad,
        "generado": generado_en.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "obras": [
            {"titulo": str(obra), "origen": "ia"}
            for obra in (obras if isinstance(obras, list) else [])
        ],
    }
    cuerpo = yaml.safe_dump(datos, sort_keys=False, allow_unicode=True)
    return f"---\n{cuerpo}---"


def renderizar_markdown(
    entidad: str,
    secciones: Dict[str, Union[str, List[str], None]],
    menciones: List[Mencion],
    generado_en: datetime,
    base: Path = Path("_meta") / "perfiles",
) -> str:
    """Render the profile as Markdown, with links relative to ``base``."""
    lineas: List[str] = [
        _frontmatter(entidad, secciones, generado_en),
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
