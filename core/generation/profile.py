"""Entity profile generation from document mentions.

Spec: openspec/changes/add-generate-profile/specs/core-generation/spec.md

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

from core.generation.glossary import _limpiar_definicion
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
        "sin listas y sin inventar datos ausentes del contexto."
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
        "ausentes del contexto."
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
        "contexto no menciona ninguna obra, responde {\"obras\": []}."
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


def generar_secciones(
    entidad: str,
    contexto: str,
    llm: LLMProvider,
    on_progress: Optional[Callable[[str, bool], None]] = None,
) -> tuple[Dict[str, Union[str, List[str], None]], List[str]]:
    """Generate the three LLM sections. Returns ``(secciones, fallos)``.

    A failing section is stored as ``None`` (rendered as a placeholder) and does
    not abort the remaining sections.
    """
    secciones: Dict[str, Union[str, List[str], None]] = {}
    fallos: List[str] = []

    for clave in SECCIONES:
        ok = True
        try:
            respuesta = llm.generar(_CONSTRUCTORES[clave](entidad, contexto))
            if clave == "resumen":
                texto = _limpiar_texto(respuesta)
                if not texto:
                    raise ValueError("la respuesta está vacía")
                secciones[clave] = texto
            else:
                items = _limpiar_lista(respuesta)
                if clave == "obras":
                    secciones[clave] = items or SIN_OBRAS
                elif not items:
                    raise ValueError("la respuesta está vacía")
                else:
                    secciones[clave] = items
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


def renderizar_markdown(
    entidad: str,
    secciones: Dict[str, Union[str, List[str], None]],
    menciones: List[Mencion],
    generado_en: datetime,
    base: Path = Path("_meta") / "perfiles",
) -> str:
    """Render the profile as Markdown, with links relative to ``base``."""
    lineas: List[str] = [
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
