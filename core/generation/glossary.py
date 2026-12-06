"""Glossary extraction and rendering.

Spec: openspec/changes/add-generate-glossary/specs/core-generation/spec.md

Pure helpers (no Rich/Typer imports). The only external side effect is the
injected LLM call for definitions.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime
from os.path import relpath
from pathlib import Path
from typing import Callable, List, Optional

from core.ingestion.llm_provider import LLMProvider
from schemas.documento import DocumentoMetadata, slugificar

PLACEHOLDER = "_(definición no disponible)_"
MARCADOR_UNO = "*(concepto en un solo documento)*"
LIMITE_CONTEXTO = 2000
MARCADOR_TRUNCADO = "... [contexto truncado]"
MINIMO_DEFINICION = 20

# Han ideographs (+ extension A), hiragana/katakana and hangul.
_PATRON_CJK = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff\u3040-\u30ff\uac00-\ud7af]")


def _contiene_cjk(texto: str) -> bool:
    """True when the text contains CJK characters (wrong answer language)."""
    return bool(_PATRON_CJK.search(texto))


@dataclass
class Referencia:
    titulo: str
    ruta: Path
    resumen: Optional[str] = None
    cuerpo: str = ""


@dataclass
class EntradaGlosario:
    clave: str
    termino: str
    variantes: List[str]
    referencias: List[Referencia]
    definicion: Optional[str] = None


def _forma_mas_frecuente(formas: List[str]) -> str:
    """Most frequent raw form; ties prefer a capitalised form, then alphabetical."""
    conteo = Counter(formas)
    maximo = max(conteo.values())
    candidatas = [forma for forma, veces in conteo.items() if veces == maximo]
    capitalizadas = [forma for forma in candidatas if forma[:1].isupper()]
    elegibles = capitalizadas or candidatas
    return min(elegibles)


def _extraer_frases(cuerpo: str, clave: str, limite: int = 2) -> List[str]:
    """Sentences from ``cuerpo`` containing ``clave`` (matched by slug)."""
    frases = re.split(r"(?<=[.!?\n])\s+", cuerpo.strip())
    encontradas: List[str] = []
    for frase in frases:
        frase = " ".join(frase.split())
        if not frase:
            continue
        if clave in slugificar(frase):
            hallazgo = frase[:300] + ("…" if len(frase) > 300 else "")
            encontradas.append(hallazgo)
            if len(encontradas) >= limite:
                break
    return encontradas


def agrupar_conceptos(
    documentos: List[tuple[DocumentoMetadata, Path]],
) -> List[EntradaGlosario]:
    """Group concepts from ``(metadata, ruta)`` pairs by slug key.

    Returns entries sorted alphabetically by slug key.
    """
    por_clave: dict[str, dict] = {}
    for doc, ruta in documentos:
        # El cuerpo no está en frontmatter; se lee desde el archivo para contexto.
        cuerpo = ""
        try:
            texto = Path(ruta).read_text(encoding="utf-8")
            # descarta frontmatter: todo lo que sigue al segundo '---'
            partes = texto.split("---", 2)
            cuerpo = partes[2].strip() if len(partes) == 3 else texto
        except OSError:
            cuerpo = ""

        vistos_en_doc: set[str] = set()
        for concepto in doc.conceptos:
            clave = slugificar(concepto)
            if not clave or clave in vistos_en_doc:
                continue
            vistos_en_doc.add(clave)
            grupo = por_clave.setdefault(
                clave, {"formas": [], "referencias": [], "rutas": set()}
            )
            grupo["formas"].append(concepto)
            if ruta not in grupo["rutas"]:
                grupo["rutas"].add(ruta)
                grupo["referencias"].append(
                    Referencia(
                        titulo=doc.titulo,
                        ruta=ruta,
                        resumen=doc.resumen,
                        cuerpo=cuerpo,
                    )
                )

    entradas: List[EntradaGlosario] = []
    for clave, grupo in por_clave.items():
        termino = _forma_mas_frecuente(grupo["formas"])
        variantes = sorted({f for f in grupo["formas"] if f != termino})
        referencias = sorted(grupo["referencias"], key=lambda r: (r.titulo, str(r.ruta)))
        entradas.append(
            EntradaGlosario(
                clave=clave,
                termino=termino,
                variantes=variantes,
                referencias=referencias,
            )
        )
    return sorted(entradas, key=lambda e: e.clave)


def construir_contexto(entrada: EntradaGlosario) -> str:
    """Build the LLM context for one glossary entry."""
    bloques: List[str] = []
    for ref in entrada.referencias:
        lineas = [f"Título: {ref.titulo}"]
        if ref.resumen:
            lineas.append(f"Resumen: {ref.resumen}")
        for frase in _extraer_frases(ref.cuerpo, entrada.clave):
            lineas.append(f"Fragmento: {frase}")
        bloques.append("\n".join(lineas))
    return "\n\n".join(bloques)


def construir_contexto_minimo(entrada: EntradaGlosario) -> str:
    """Titles and summaries only, without body excerpts (retry context)."""
    bloques: List[str] = []
    for ref in entrada.referencias:
        lineas = [f"Título: {ref.titulo}"]
        if ref.resumen:
            lineas.append(f"Resumen: {ref.resumen}")
        bloques.append("\n".join(lineas))
    return "\n\n".join(bloques)


def truncar_contexto(contexto: str, limite: int = LIMITE_CONTEXTO) -> str:
    """Cap ``contexto`` at ``limite`` characters, marker included."""
    if limite <= 0 or len(contexto) <= limite:
        return contexto
    marca = "\n" + MARCADOR_TRUNCADO
    if len(marca) >= limite:
        return MARCADOR_TRUNCADO[:limite]
    return contexto[: limite - len(marca)].rstrip() + marca


def parsear_glosario(markdown: str) -> dict[str, str]:
    """Map slug key -> definition from a rendered glossary.

    Variant lines and the single-document marker are ignored so they are not
    duplicated when the glossary is re-rendered.
    """
    definiciones: dict[str, str] = {}
    secciones = re.split(r"^### ", markdown, flags=re.MULTILINE)[1:]
    for seccion in secciones:
        lineas = seccion.splitlines()
        if not lineas:
            continue
        termino = lineas[0].strip()
        if not termino:
            continue
        cuerpo = "\n".join(lineas[1:]).split("**Referencias:**", 1)[0]
        restantes: List[str] = []
        for linea in cuerpo.splitlines():
            limpia = linea.strip()
            if not limpia:
                continue
            if limpia.startswith("*(también aparece como:"):
                continue
            if limpia == MARCADOR_UNO:
                continue
            restantes.append(limpia)
        definiciones[slugificar(termino)] = "\n".join(restantes).strip()
    return definiciones


def prompt_definicion(termino: str, contexto: str) -> str:
    """Prompt asking for a short, plain-text definition."""
    return (
        "Eres un curador de conocimiento. Define el término siguiente para un glosario.\n"
        f'Término: "{termino}"\n\n'
        "Contexto (documentos donde aparece):\n"
        f"{contexto}\n\n"
        "IMPORTANTE: Responde SOLO con la definición en 2 o 3 frases, en texto plano. "
        "Sin preámbulo, sin comillas, sin markdown, sin listas. "
        "NO uses JSON ni llaves, NO repitas el término como clave. "
        "Responde ÚNICAMENTE en español. No uses otros idiomas bajo ninguna "
        "circunstancia."
    )


def _limpiar_definicion(respuesta: str) -> str:
    """Strip fences/JSON/quotes some models add; empty output becomes invalid."""
    texto = respuesta.strip()
    texto = re.sub(r"^```[a-zA-Z]*\s*", "", texto)
    texto = re.sub(r"\s*```$", "", texto).strip()

    if texto.startswith("{"):
        try:
            datos = json.loads(texto)
        except json.JSONDecodeError:
            datos = None
        if isinstance(datos, dict):
            valores = [
                valor.strip()
                for valor in datos.values()
                if isinstance(valor, str) and valor.strip()
            ]
            texto = valores[0] if len(valores) == 1 else ""
        elif isinstance(datos, str):
            texto = datos.strip()
        elif datos is None and texto.endswith("}"):
            texto = ""

    if len(texto) >= 2 and texto[0] == texto[-1] and texto[0] in "\"'":
        texto = texto[1:-1].strip()
    return texto


def generar_definiciones(
    entradas: List[EntradaGlosario],
    llm: LLMProvider,
    on_progress: Optional[Callable[[str, bool], None]] = None,
) -> List[str]:
    """Fill ``entrada.definicion`` for each entry. Returns list of failures.

    The context is truncated before each call. A definition shorter than
    ``MINIMO_DEFINICION`` triggers exactly one retry with a minimal context
    (titles and summaries only).
    """
    fallos: List[str] = []
    for entrada in entradas:
        try:
            contexto = truncar_contexto(construir_contexto(entrada))
            respuesta = llm.generar(prompt_definicion(entrada.termino, contexto))
            definicion = _limpiar_definicion(respuesta)
            if len(definicion) < MINIMO_DEFINICION:
                contexto_minimo = truncar_contexto(
                    construir_contexto_minimo(entrada)
                )
                respuesta = llm.generar(
                    prompt_definicion(entrada.termino, contexto_minimo)
                )
                definicion = _limpiar_definicion(respuesta)
            if len(definicion) < MINIMO_DEFINICION:
                raise ValueError(
                    "la definición devuelta está vacía o es demasiado corta"
                )
            if _contiene_cjk(definicion):
                raise ValueError(
                    "la definición contiene caracteres CJK (idioma incorrecto)"
                )
            entrada.definicion = definicion
            ok = True
        except Exception as exc:  # no abortar el glosario por un término
            entrada.definicion = PLACEHOLDER
            fallos.append(f"{entrada.termino}: {exc}")
            ok = False
        if on_progress:
            on_progress(entrada.termino, ok)
    return fallos


def _enlace(titulo: str, ruta: Path, base: Path) -> str:
    texto = titulo if len(titulo) <= 60 else titulo[:59].rstrip() + "…"
    relativo = Path(relpath(ruta, start=base)).as_posix()
    return f"- [{texto}]({relativo})"


def renderizar_markdown(
    entradas: List[EntradaGlosario], generado_en: datetime, base: Path = Path("_meta")
) -> str:
    """Render the full glossary as Markdown."""
    lineas: List[str] = [
        "# Glosario",
        "",
        f"Generado automáticamente el {generado_en.strftime('%Y-%m-%dT%H:%M:%SZ')}",
        "",
        "## Términos",
        "",
    ]
    for entrada in entradas:
        lineas.append(f"### {entrada.termino}")
        if entrada.variantes:
            variantes = ", ".join(entrada.variantes)
            lineas.append(f"*(también aparece como: {variantes})*")
        lineas.append("")
        lineas.append(entrada.definicion or PLACEHOLDER)
        lineas.append("")
        if len(entrada.referencias) == 1:
            lineas.append(MARCADOR_UNO)
            lineas.append("")
        lineas.append("**Referencias:**")
        for ref in entrada.referencias:
            lineas.append(_enlace(ref.titulo, ref.ruta, base))
        lineas.append("")
    return "\n".join(lineas).rstrip() + "\n"
