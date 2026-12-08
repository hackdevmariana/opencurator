"""Document splitting into chapter files.

Spec: openspec/changes/add-split-command/specs/core-generation/spec.md
Spec: openspec/changes/add-split-from-index/specs/core-generation/spec.md

Pure helpers (no Rich/Typer imports). Splitting reads and writes Markdown
files; the LLM strategy is the only external service and it is injected.
"""

from __future__ import annotations

import json
import re
import unicodedata
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable, List, Optional

from core.ingestion.llm_provider import LLMProvider
from core.query import rutas_documentos
from schemas.documento import DocumentoMetadata
from schemas.revision import RevisionMetadata

#: Default heading patterns; a custom pattern REPLACES them.
PATRONES_POR_DEFECTO = (
    r"^Capítulo \d+",
    r"^## .+",
    r"^PARTE [\dIVXLCDM]+",
)
MAX_CANDIDATOS_INDICE = 300
LONGITUD_FALLBACK_LLM = 5000
ESTRATEGIAS = ("heuristica", "llm")


@dataclass(frozen=True)
class PuntoDivision:
    """A detected division point: character offset and section title."""

    posicion: int
    titulo_seccion: str


def _limpiar_titulo(linea: str) -> str:
    texto = linea.strip()
    if texto.startswith("#"):
        texto = texto.lstrip("#").strip()
    return texto


def _lineas_con_offset(texto: str) -> Iterable[tuple[int, str]]:
    """Yield ``(offset, line)`` pairs, offsets relative to ``texto``."""
    offset = 0
    for linea in texto.splitlines(keepends=True):
        yield offset, linea.rstrip("\r\n")
        offset += len(linea)


def _compilar_patrones(patron: Optional[str]) -> List[re.Pattern]:
    patrones = (patron,) if patron is not None else PATRONES_POR_DEFECTO
    compilados: List[re.Pattern] = []
    for uno in patrones:
        try:
            compilados.append(re.compile(uno, re.IGNORECASE))
        except re.error as exc:
            raise ValueError(f"Patrón inválido: '{uno}' ({exc}).") from exc
    return compilados


def _candidatos(cuerpo: str, patron: Optional[str]) -> List[PuntoDivision]:
    regexes = _compilar_patrones(patron)
    puntos: List[PuntoDivision] = []
    for offset, linea in _lineas_con_offset(cuerpo):
        if any(regex.search(linea) for regex in regexes):
            puntos.append(PuntoDivision(offset, _limpiar_titulo(linea)))
    return puntos


def _extraer_array_json(respuesta: str) -> list:
    texto = respuesta.strip()
    texto = re.sub(r"^```[a-zA-Z]*\s*", "", texto)
    texto = re.sub(r"\s*```$", "", texto).strip()
    inicio = texto.find("[")
    fin = texto.rfind("]")
    if inicio == -1 or fin == -1 or fin < inicio:
        raise ValueError("la respuesta del LLM no contiene un array JSON")
    return json.loads(texto[inicio : fin + 1])


def _enteros(datos: Iterable) -> set[int]:
    numeros: set[int] = set()
    for valor in datos:
        if isinstance(valor, bool):
            continue
        if isinstance(valor, int):
            numeros.add(valor)
        elif isinstance(valor, str) and valor.strip().isdigit():
            numeros.add(int(valor.strip()))
    return numeros


def prompt_indice_candidatos(titulo: str, candidatos: List[PuntoDivision]) -> str:
    """Prompt asking the LLM to pick natural divisions from a candidate index."""
    referencia = f'del documento "{titulo}"' if titulo else "del documento"
    lineas = [
        "Eres un curador de conocimiento. Este es el índice de posibles "
        f"divisiones {referencia}.",
        "Elige las que sean puntos de división naturales en capítulos.",
        "",
    ]
    for candidato in candidatos[:MAX_CANDIDATOS_INDICE]:
        lineas.append(f"{candidato.posicion}: {candidato.titulo_seccion}")
    lineas.append("")
    lineas.append(
        "IMPORTANTE: Responde SOLO con un array JSON de números: las posiciones "
        "elegidas, copiadas exactamente de la primera columna. No inventes "
        "posiciones."
    )
    return "\n".join(lineas)


def prompt_lineas_iniciales(titulo: str, lineas_numeradas: str) -> str:
    """Prompt asking the LLM to pick division lines from a numbered excerpt."""
    referencia = f'del documento "{titulo}"' if titulo else "del documento"
    return (
        f"Eres un curador de conocimiento. Este es el inicio {referencia}, "
        "con líneas numeradas.\n\n"
        f"{lineas_numeradas}\n\n"
        "IMPORTANTE: Responde SOLO con un array JSON de números de línea donde "
        "empiece cada capítulo o sección natural. No expliques nada."
    )


def _seleccion_por_indice(
    candidatos: List[PuntoDivision], llm: LLMProvider, titulo: str
) -> List[PuntoDivision]:
    respuesta = llm.generar(prompt_indice_candidatos(titulo, candidatos))
    elegidas = _enteros(_extraer_array_json(respuesta))
    return [candidato for candidato in candidatos if candidato.posicion in elegidas]


def _seleccion_por_texto(cuerpo: str, llm: LLMProvider, titulo: str) -> List[PuntoDivision]:
    extracto = cuerpo[:LONGITUD_FALLBACK_LLM]
    lineas = list(_lineas_con_offset(extracto))
    numeradas = "\n".join(
        f"{indice}: {linea}" for indice, (_, linea) in enumerate(lineas, start=1)
    )
    respuesta = llm.generar(prompt_lineas_iniciales(titulo, numeradas))
    elegidas = _enteros(_extraer_array_json(respuesta))
    return [
        PuntoDivision(offset, _limpiar_titulo(linea))
        for indice, (offset, linea) in enumerate(lineas, start=1)
        if indice in elegidas
    ]


def detectar_secciones(
    cuerpo: str,
    estrategia: str,
    *,
    llm: Optional[LLMProvider] = None,
    patron: Optional[str] = None,
) -> List[PuntoDivision]:
    """Detect chapter boundaries, sorted by ascending position."""
    if estrategia not in ESTRATEGIAS:
        raise ValueError(
            f"Estrategia inválida: '{estrategia}'. Usa: heuristica, llm."
        )
    if estrategia == "heuristica":
        return _candidatos(cuerpo, patron)

    if llm is None:
        raise ValueError("La estrategia 'llm' requiere un proveedor LLM.")
    candidatos = _candidatos(cuerpo, patron)
    if candidatos:
        puntos = _seleccion_por_indice(candidatos, llm, "")
    else:
        puntos = _seleccion_por_texto(cuerpo, llm, "")
    return sorted(puntos, key=lambda punto: punto.posicion)


def _normalizar_con_mapa(texto: str) -> tuple[str, List[int]]:
    """Casefolded, accent-stripped, space-collapsed text plus original indices.

    Every whitespace run becomes a single space mapped to its first original
    character, so titles wrapped over several lines still match their index
    line and each normalized index maps back to the ORIGINAL string.
    """
    normalizado: List[str] = []
    indices: List[int] = []
    en_espacio = False
    for indice, caracter in enumerate(texto):
        if caracter.isspace():
            if not en_espacio:
                normalizado.append(" ")
                indices.append(indice)
                en_espacio = True
            continue
        en_espacio = False
        descompuesto = unicodedata.normalize("NFD", caracter)
        for parte in descompuesto:
            if unicodedata.category(parte) == "Mn":
                continue
            for plegado in parte.casefold():
                normalizado.append(plegado)
                indices.append(indice)
    return "".join(normalizado), indices


def _posicion_del_titulo(
    cuerpo: str, cuerpo_norm: str, mapa: List[int], aguja: str
) -> Optional[int]:
    """Offset of the title in the original body, preferring a line-end match."""
    inicio = cuerpo_norm.find(aguja)
    if inicio == -1:
        return None
    primera = mapa[inicio]
    while inicio != -1:
        fin_original = mapa[inicio + len(aguja) - 1] + 1
        resto = cuerpo[fin_original:]
        salto = resto.find("\n")
        cola = resto if salto == -1 else resto[:salto]
        if not cola.strip():
            return mapa[inicio]
        inicio = cuerpo_norm.find(aguja, inicio + 1)
    return primera


def detectar_secciones_desde_indices(
    cuerpo: str, titulos: List[str]
) -> List[PuntoDivision]:
    """Locate a human-provided index of chapter titles in the body.

    Titles are compared normalized (case, accents and whitespace insensitive);
    for each one the first occurrence that ends a line wins, with fallback to
    the first free occurrence. TOC lines (``TÍTULO ......... 12``) therefore
    lose against the real heading. Returns the points sorted by position.
    """
    cuerpo_norm, mapa = _normalizar_con_mapa(cuerpo)
    vistos: set[str] = set()
    puntos: List[PuntoDivision] = []
    for titulo in titulos:
        limpio = " ".join(titulo.split())
        if not limpio:
            continue
        aguja, _ = _normalizar_con_mapa(limpio)
        if not aguja or aguja in vistos:
            continue
        vistos.add(aguja)
        posicion = _posicion_del_titulo(cuerpo, cuerpo_norm, mapa, aguja)
        if posicion is None:
            continue
        puntos.append(PuntoDivision(posicion, limpio))
    return sorted(puntos, key=lambda punto: punto.posicion)


def _cuerpo_sin_frontmatter(texto: str) -> str:
    partes = texto.split("---", 2)
    return partes[2].strip() if len(partes) >= 3 else ""


def _resolver(
    base: Path, id_o_nombre: str
) -> tuple[Path, DocumentoMetadata, str]:
    """Resolve a document by exact id or file stem."""
    for ruta in rutas_documentos(base):
        try:
            texto = ruta.read_text(encoding="utf-8")
            doc = DocumentoMetadata.desde_markdown(texto)
        except Exception:
            continue
        if doc.id == id_o_nombre or ruta.stem == id_o_nombre:
            return ruta, doc, _cuerpo_sin_frontmatter(texto)
    raise FileNotFoundError(f"No existe el documento '{id_o_nombre}'.")


def dividir_en_capitulos(
    base: Path,
    id_documento: str,
    estrategia: str,
    *,
    llm: Optional[LLMProvider] = None,
    patron: Optional[str] = None,
    salida: Optional[Path] = None,
    titulos_indice: Optional[List[str]] = None,
) -> List[Path]:
    """Split a document into ``cap-NN.md`` chapter files.

    When ``titulos_indice`` is given, detection uses that index instead of
    ``estrategia`` (``llm`` and ``patron`` are ignored). Returns the written
    paths in chapter order; an empty list when no section is detected.
    """
    ruta, doc, cuerpo = _resolver(base, id_documento)
    encabezado = f"# {doc.titulo}"
    if cuerpo.startswith(encabezado):
        cuerpo = cuerpo[len(encabezado) :].lstrip("\n")
    if titulos_indice is not None:
        puntos = detectar_secciones_desde_indices(cuerpo, titulos_indice)
    else:
        puntos = detectar_secciones(cuerpo, estrategia, llm=llm, patron=patron)
    if not puntos:
        return []
    if puntos[0].posicion > 0:
        puntos = [PuntoDivision(0, doc.titulo)] + puntos
    puntos = sorted(puntos, key=lambda punto: punto.posicion)

    destino = Path(salida) if salida is not None else ruta.parent / doc.id
    destino.mkdir(parents=True, exist_ok=True)

    escritos: List[Path] = []
    numero = 0
    for indice, punto in enumerate(puntos):
        fin = puntos[indice + 1].posicion if indice + 1 < len(puntos) else len(cuerpo)
        fragmento = cuerpo[punto.posicion : fin].strip()
        if not fragmento:
            continue
        numero += 1
        titulo_seccion = punto.titulo_seccion or doc.titulo
        titulo = (
            doc.titulo
            if titulo_seccion == doc.titulo
            else f"{doc.titulo} — {titulo_seccion}"
        )
        capitulo = doc.model_copy(
            deep=True,
            update={
                "id": f"{doc.id}-cap-{numero:02d}",
                "titulo": titulo,
                "fecha_modificacion": datetime.now(timezone.utc),
                "hash_cuerpo": None,
                "revision": RevisionMetadata(),
                "libro_original": doc.id,
                "numero_capitulo": numero,
            },
        )
        archivo = destino / f"cap-{numero:02d}.md"
        archivo.write_text(capitulo.to_markdown(fragmento), encoding="utf-8")
        escritos.append(archivo)
    return escritos
