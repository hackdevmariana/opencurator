"""Clasificación LLM de archivos sueltos para triage previo a la ingesta.

Spec: openspec/changes/add-triage-command/specs/core-classification/spec.md
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from pypdf import PdfReader

from core.ingestion.llm_provider import LLMProvider

CATEGORIAS = (
    "Libro",
    "Articulo",
    "Ensayo",
    "Capitulo",
    "Resumen",
    "Resena",
    "Anuncio",
    "Legislacion",
    "Otro",
)
CATEGORIA_ERROR = "Desconocido"
PAGINAS_TRIAGE = 5
MAX_CHARS = 6000

_CONFIANZAS_VALIDAS = {"alta", "media", "baja"}
_EXT_TEXTO = {".md", ".txt"}


@dataclass(frozen=True)
class Clasificacion:
    """Resultado de clasificación de un archivo."""

    categoria: str
    confianza: str


def extraer_texto(ruta: Path) -> str:
    """Devuelve texto truncado del archivo para clasificarlo.

    PDF: lee como máximo las primeras ``PAGINAS_TRIAGE`` páginas con pypdf.
    Markdown/texto: lectura directa. El resultado se trunca a ``MAX_CHARS``.
    Lanza ``ValueError`` si el archivo es ilegible o no contiene texto.
    """
    extension = ruta.suffix.lower()
    try:
        if extension == ".pdf":
            texto = _extraer_pdf(ruta)
        elif extension in _EXT_TEXTO:
            texto = ruta.read_text(encoding="utf-8", errors="replace")
        else:
            raise ValueError(f"Extensión no soportada para triage: {extension}")
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError(f"No se pudo leer '{ruta.name}': {exc}") from exc

    texto = texto.strip()
    if not texto:
        raise ValueError(f"El archivo '{ruta.name}' no contiene texto legible.")
    return texto[:MAX_CHARS]


def _extraer_pdf(ruta: Path) -> str:
    """Extrae texto de las primeras páginas de un PDF con pypdf."""
    with ruta.open("rb") as archivo:
        lector = PdfReader(archivo)
        paginas = lector.pages[:PAGINAS_TRIAGE]
        partes = []
        for pagina in paginas:
            partes.append(pagina.extract_text() or "")
    return "\n".join(partes)


def prompt_clasificacion(texto: str) -> str:
    """Construye el prompt estricto de clasificación (sin llamar al LLM)."""
    return (
        "Clasifica el siguiente texto en UNA sola categoría para un triage de "
        "curación de conocimiento. Usa estas definiciones:\n"
        "- Libro: obra completa con estructura de capítulos.\n"
        "- Articulo: texto académico o de prensa, sin estructura de libro.\n"
        "- Ensayo: texto argumentativo extenso, no académico formal.\n"
        "- Capitulo: fragmento de un libro (1-2 capítulos sueltos).\n"
        "- Resumen: síntesis de un libro mayor (3-10 páginas que resumen una "
        "obra de 200+). Conocimiento de segunda mano, NO fuente primaria.\n"
        "- Resena: crítica literaria sobre un libro. Opinión sobre la obra, "
        "no la obra.\n"
        "- Anuncio: material promocional/editorial (folletos, teasers, fichas de "
        "venta con ISBN y precio). NO debe ingestarse como fuente.\n"
        "- Legislacion: Documentos oficiales, leyes, decretos, normativas, "
        "convocatorias de subvenciones, resoluciones administrativas. Se "
        "caracterizan por lenguaje jurídico, estructura de artículos/"
        "disposiciones, y propósito regulatorio o administrativo. Ejemplo: "
        "\"Real Decreto 463/2020\", \"Ley Orgánica 3/2018\", "
        "\"Convocatoria de subvenciones BOE-A-2020-4567\".\n"
        "- Otro: no clasificable.\n\n"
        "Ejemplos de distinción:\n"
        "- Un PDF de 3 páginas con ISBN, precio, QR de compra y sin contenido "
        "argumentativo es un Anuncio, no un Libro.\n"
        "- Un PDF que resume los puntos clave de una obra mayor es un Resumen, "
        "no un Libro.\n"
        "- Un PDF que critica o analiza una obra existente es una Reseña, no "
        "un Libro.\n"
        "- Un Real Decreto o una norma con número de BOE es Legislacion, no un "
        "Articulo ni un Otro.\n\n"
        "IMPORTANTE: responde SOLO con un JSON válido, sin texto adicional, sin "
        "markdown. La forma exacta es:\n"
        '{"categoria": "<una de: Libro, Articulo, Ensayo, Capitulo, Resumen, '
        'Resena, Anuncio, Legislacion, Otro>", "confianza": "alta|media|baja"}\n\n'
        "Texto a clasificar:\n"
        "---\n"
        f"{texto}\n"
        "---"
    )


def clasificar_archivo(texto: str, llm: LLMProvider) -> Clasificacion:
    """Clasifica ``texto`` con el LLM y devuelve una ``Clasificacion``.

    Lanza ``ValueError`` si la respuesta no es JSON utilizable o si la
    categoría/confianza no son válidas. Nunca devuelve un fallback silencioso.
    """
    respuesta = llm.generar(prompt_clasificacion(texto))
    datos = _extraer_json(respuesta)
    return _validar_clasificacion(datos)


def _extraer_json(respuesta: str) -> dict:
    """Parsea el JSON de la respuesta, tolerando code fences."""
    limpio = respuesta.strip()
    if limpio.startswith("```"):
        lineas = [l for l in limpio.splitlines() if not l.strip().startswith("```")]
        limpio = "\n".join(lineas).strip()
    # intenta objeto directo
    inicio = limpio.find("{")
    fin = limpio.rfind("}")
    if inicio == -1 or fin == -1 or fin < inicio:
        raise ValueError("La respuesta del LLM no contiene un JSON de clasificación.")
    bloque = limpio[inicio : fin + 1]
    try:
        datos = json.loads(bloque)
    except json.JSONDecodeError as exc:
        raise ValueError("La respuesta del LLM no es JSON válido.") from exc
    if not isinstance(datos, dict):
        raise ValueError("La respuesta del LLM no es un objeto JSON.")
    return datos


def _validar_clasificacion(datos: dict) -> Clasificacion:
    """Valida y normaliza el dict JSON a ``Clasificacion``."""
    categoria = datos.get("categoria")
    confianza = datos.get("confianza")
    if not isinstance(categoria, str) or not isinstance(confianza, str):
        raise ValueError("El JSON de clasificación debe incluir 'categoria' y 'confianza' como strings.")
    if categoria not in CATEGORIAS:
        raise ValueError(
            f"Categoría inválida: {categoria!r}. Permitidas: {', '.join(CATEGORIAS)}."
        )
    confianza_norm = confianza.strip().lower()
    if confianza_norm not in _CONFIANZAS_VALIDAS:
        raise ValueError(
            f"Confianza inválida: {confianza!r}. Permitidas: alta, media, baja."
        )
    return Clasificacion(categoria=categoria, confianza=confianza_norm)
