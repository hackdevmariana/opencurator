"""Quote extraction and rendering.

Spec: openspec/changes/add-generate-quotes/specs/core-generation/spec.md

Pure helpers (no Rich/Typer imports). The only external side effects are the
injected LLM calls (one per text chunk in book mode, one in topic mode).
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import datetime
from os.path import relpath
from pathlib import Path
from typing import Iterable, List, Optional

import yaml

from core.ingestion.llm_provider import LLMProvider
from core.query import buscar_documentos, rutas_documentos
from schemas.documento import DocumentoMetadata

#: Long books exceed any local LLM context, so bodies are split and each
#: fragment is queried separately. Accepted trade-off: more LLM calls, full
#: coverage.
TAMANO_CHUNK = 10_000
SOLAPE_CHUNK = 1_000
MAX_CITAS = 15
MAX_RESULTADOS_TEMA = 20

#: Local models often paraphrase or truncate their JSON; a bounded retry keeps
#: the command useful without hammering the model.
MAX_INTENTOS_EXTRACCION = 3

#: Shorter candidates are page references or leftovers, not knowledge. A quote
#: must clear BOTH thresholds to survive.
MINIMO_PALABRAS_CITA = 15
MINIMO_CARACTERES_CITA = 80


@dataclass(frozen=True)
class Cita:
    """A verified verbatim quote attributed to one document."""

    texto: str
    documento_id: str
    documento_titulo: str
    ruta: Path
    autor: Optional[str]


def _normalizar_espacios(texto: str) -> str:
    """Collapse every whitespace run into a single space and trim the ends."""
    return " ".join(texto.split())


def _limpiar_cita(texto: str) -> str:
    """Normalize spaces and drop snippet ellipsis markers at both ends."""
    limpio = _normalizar_espacios(texto)
    cambio = True
    while cambio:
        cambio = False
        for marca in ("…", "..."):
            if limpio.startswith(marca):
                limpio = limpio[len(marca) :].strip()
                cambio = True
            if limpio.endswith(marca):
                limpio = limpio[: -len(marca)].strip()
                cambio = True
    return limpio


def verificar_cita_textual(cita: str, cuerpo: str) -> bool:
    """True when ``cita`` appears literally in ``cuerpo``.

    Only whitespace runs (spaces, tabs, newlines) are normalized; case,
    accents and punctuation are compared as-is so paraphrases fail.
    """
    normalizada = _normalizar_espacios(cita)
    if not normalizada:
        return False
    return normalizada in _normalizar_espacios(cuerpo)


def cita_util(texto: str) -> bool:
    """True when ``texto`` is long enough to be a useful quote.

    Requires at least ``MINIMO_PALABRAS_CITA`` words AND
    ``MINIMO_CARACTERES_CITA`` characters, so both page references and very
    short fragments are dropped before the (more expensive) verification.
    """
    return (
        len(texto.split()) >= MINIMO_PALABRAS_CITA
        and len(texto) >= MINIMO_CARACTERES_CITA
    )


def _dividir_en_chunks(
    cuerpo: str, tamano: int = TAMANO_CHUNK, solape: int = SOLAPE_CHUNK
) -> List[str]:
    """Split ``cuerpo`` into overlapping fragments of about ``tamano`` chars."""
    if tamano <= 0:
        raise ValueError("El tamaño de chunk debe ser positivo.")
    if solape < 0 or solape >= tamano:
        raise ValueError("El solape debe estar entre 0 y el tamaño de chunk.")
    texto = cuerpo.strip()
    if not texto:
        return []
    if len(texto) <= tamano:
        return [texto]
    paso = tamano - solape
    chunks: List[str] = []
    inicio = 0
    while inicio < len(texto):
        fin = min(inicio + tamano, len(texto))
        chunks.append(texto[inicio:fin])
        if fin == len(texto):
            break
        inicio += paso
    return chunks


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


def _extraer_items(respuesta: str) -> list:
    """Recover the list of items from an LLM answer.

    Handles a pure JSON array, JSON wrapped in a Markdown code fence, JSON
    mixed with explanatory text, a single object (returned as a one-element
    list), an object wrapping the array (e.g. ``{"citas": [...]}``) and a bare
    list of quoted strings. Raises ``ValueError`` when nothing can be recovered
    so parse errors never look like "no quotes found".
    """
    texto = respuesta.strip()
    texto = re.sub(r"^```[a-zA-Z]*\s*", "", texto)
    texto = re.sub(r"\s*```$", "", texto).strip()
    coincidencia = re.search(r"\[.*\]", texto, re.DOTALL)
    segmento = coincidencia.group(0) if coincidencia else texto

    try:
        datos: object = json.loads(segmento)
    except json.JSONDecodeError:
        datos = None
    if isinstance(datos, list):
        return datos
    if isinstance(datos, dict):
        if isinstance(datos.get("texto"), str):
            return [datos]
        for valor in datos.values():
            if isinstance(valor, list):
                return valor
        return [datos]

    candidatas = re.findall(r'"([^"\n]+)"', segmento) or re.findall(
        r"'([^'\n]+)'", segmento
    )
    if candidatas:
        return candidatas

    muestra = _normalizar_espacios(texto)[:200]
    raise ValueError(
        f"la respuesta del LLM no contiene un array JSON: {muestra}"
    )


def prompt_citas_fragmento(titulo: str, fragmento: str) -> str:
    """Prompt asking for the most important verbatim quotes of one fragment."""
    return (
        "Eres un curador de conocimiento. Extrae las citas textuales más "
        "importantes de este fragmento de un documento.\n"
        f'Documento: "{titulo}"\n\n'
        "Fragmento:\n"
        f"{fragmento}\n\n"
        "IMPORTANTE: Responde SOLO con un array JSON de strings. Cada cita debe "
        "ser TEXTUAL: cópiala literalmente del fragmento, sin parafrasear, sin "
        "traducir y sin corregir la ortografía. Devuelve como mucho 10 citas."
    )


def prompt_citas_tema(tema: str, resultados: Iterable) -> str:
    """Prompt asking for quotes about a theme, attributed to result ids."""
    lineas = [
        f'Tema: "{tema}".\n',
        "Fragmentos disponibles (id · título · extracto):",
    ]
    for resultado in resultados:
        lineas.append(
            f"- {resultado.id} · {resultado.titulo} · {resultado.snippet}"
        )
    lineas.append("")
    lineas.append(
        "Copia literalmente UNA sola frase larga (mínimo 20 palabras) de cada "
        "extracto relevante que mencione el tema. La frase debe estar "
        "completa: desde su primera palabra hasta el punto final, sin "
        "recortarla y sin cambiarla. No reordenes palabras, no unas dos frases "
        "y no corrijas palabras cortadas. Cada cita debe existir palabra por "
        "palabra en su extracto y su documento_id debe ser uno de los ids "
        "listados arriba."
    )
    lineas.append(
        'Salida: array JSON [{"texto": "<frase larga completa>", '
        '"documento_id": "<id>"}] con entre 1 y 15 citas.'
    )
    return "\n".join(lineas)


def _parsear_citas_fragmento(respuesta: str) -> List[str]:
    citas: List[str] = []
    for item in _extraer_items(respuesta):
        if isinstance(item, str):
            citas.append(item)
        elif isinstance(item, dict):
            texto = item.get("texto")
            if isinstance(texto, str):
                citas.append(texto)
    return citas


def _parsear_citas_tema(respuesta: str) -> List[dict]:
    """Normalize items to ``{"texto": str, "documento_id": str | None}``."""
    items: List[dict] = []
    for item in _extraer_items(respuesta):
        if isinstance(item, str):
            items.append({"texto": item, "documento_id": None})
            continue
        if not isinstance(item, dict):
            continue
        texto = item.get("texto")
        if not isinstance(texto, str):
            continue
        documento_id = item.get("documento_id")
        items.append(
            {
                "texto": texto,
                "documento_id": (
                    documento_id
                    if isinstance(documento_id, str) and documento_id
                    else None
                ),
            }
        )
    return items


def _atribuir_por_snippet(
    texto: str, resultados: Iterable
) -> Optional[str]:
    """First result whose normalized snippet contains ``texto``, if any."""
    normalizado = _normalizar_espacios(texto)
    for resultado in resultados:
        if normalizado in _normalizar_espacios(resultado.snippet):
            return resultado.id
    return None


def _citas_de_cuerpo(
    cuerpo: str,
    doc: DocumentoMetadata,
    ruta: Path,
    llm: LLMProvider,
    vistos: set[str],
    citas: List[Cita],
) -> bool:
    """Extract verified quotes from one body into shared state.

    Returns True when ``MAX_CITAS`` was reached.
    """
    autor = doc.autor[0] if doc.autor else None
    for chunk in _dividir_en_chunks(cuerpo):
        prompt = prompt_citas_fragmento(doc.titulo, chunk)
        for intento in range(MAX_INTENTOS_EXTRACCION):
            try:
                candidatas = _parsear_citas_fragmento(llm.generar(prompt))
            except ValueError:
                if intento == MAX_INTENTOS_EXTRACCION - 1:
                    raise
                continue
            utiles = 0
            for candidata in candidatas:
                texto = _limpiar_cita(candidata)
                if not texto or texto in vistos:
                    continue
                if not cita_util(texto):
                    continue
                utiles += 1
                if not verificar_cita_textual(texto, cuerpo):
                    continue
                vistos.add(texto)
                citas.append(
                    Cita(
                        texto=texto,
                        documento_id=doc.id,
                        documento_titulo=doc.titulo,
                        ruta=ruta,
                        autor=autor,
                    )
                )
                if len(citas) >= MAX_CITAS:
                    return True
            if utiles:
                break
    return False


def _capitulos_del_documento(
    ruta: Path, doc: DocumentoMetadata
) -> List[tuple[Path, DocumentoMetadata, str]]:
    """Chapter files next to ``ruta`` (``<dir>/<id>/*.md``), in order."""
    carpeta = ruta.parent / doc.id
    if not carpeta.is_dir():
        return []
    capitulos: List[tuple[Path, DocumentoMetadata, str]] = []
    for archivo in carpeta.glob("*.md"):
        try:
            texto = archivo.read_text(encoding="utf-8")
            capitulo = DocumentoMetadata.desde_markdown(texto)
        except Exception:
            continue
        capitulos.append(
            (archivo, capitulo, _cuerpo_sin_frontmatter(texto))
        )
    capitulos.sort(
        key=lambda item: (
            item[1].numero_capitulo is None,
            item[1].numero_capitulo or 0,
            item[0].name,
        )
    )
    return capitulos


def extraer_citas_libro(
    base: Path, id_documento: str, llm: LLMProvider
) -> List[Cita]:
    """Extract verified quotes from one document.

    When the document has a chapter folder, chapters are processed one by one
    (their own bodies, global dedupe); otherwise the complete body is chunked.
    At most ``MAX_CITAS`` quotes are returned in discovery order.
    """
    ruta, doc, cuerpo = _resolver(base, id_documento)
    vistos: set[str] = set()
    citas: List[Cita] = []

    capitulos = _capitulos_del_documento(ruta, doc)
    if capitulos:
        for archivo, capitulo, capitulo_cuerpo in capitulos:
            if _citas_de_cuerpo(
                capitulo_cuerpo, capitulo, archivo, llm, vistos, citas
            ):
                break
    else:
        _citas_de_cuerpo(cuerpo, doc, ruta, llm, vistos, citas)
    return citas


def extraer_citas_tema(base: Path, tema: str, llm: LLMProvider) -> List[Cita]:
    """Extract verified quotes about ``tema`` from search snippets.

    Only snippets are sent to the LLM (they are already short), while every
    candidate is verified against the full body of its attributed document.
    """
    resultados = buscar_documentos(base, tema)[:MAX_RESULTADOS_TEMA]
    if not resultados:
        return []
    por_id = {resultado.id: resultado for resultado in resultados}
    prompt = prompt_citas_tema(tema, resultados)

    vistos: set[str] = set()
    documentos: dict[str, tuple[Path, DocumentoMetadata, str]] = {}
    citas: List[Cita] = []
    for intento in range(MAX_INTENTOS_EXTRACCION):
        try:
            items = _parsear_citas_tema(llm.generar(prompt))
        except ValueError:
            if intento == MAX_INTENTOS_EXTRACCION - 1:
                raise
            continue
        for item in items:
            texto = _limpiar_cita(item["texto"])
            if not texto or texto in vistos:
                continue
            if not cita_util(texto):
                continue
            documento_id = item.get("documento_id")
            if not documento_id or documento_id not in por_id:
                documento_id = _atribuir_por_snippet(texto, resultados)
            if not documento_id:
                continue
            if documento_id not in documentos:
                documentos[documento_id] = _resolver(base, documento_id)
            ruta, doc, cuerpo = documentos[documento_id]
            if not verificar_cita_textual(texto, cuerpo):
                continue
            vistos.add(texto)
            citas.append(
                Cita(
                    texto=texto,
                    documento_id=doc.id,
                    documento_titulo=doc.titulo,
                    ruta=ruta,
                    autor=doc.autor[0] if doc.autor else None,
                )
            )
            if len(citas) >= MAX_CITAS:
                return citas
        if citas:
            break
    return citas


def _enlace(cita: Cita, base: Path) -> str:
    titulo = cita.documento_titulo
    texto = titulo if len(titulo) <= 60 else titulo[:59].rstrip() + "…"
    relativo = Path(relpath(cita.ruta, start=base)).as_posix()
    return f"— [{texto}]({relativo}) ({cita.documento_id})"


def renderizar_citas(
    citas: List[Cita],
    tema: str,
    generado_en: datetime,
    modo: str,
    documento_origen: Optional[str] = None,
    base: Path = Path("_meta") / "citas",
) -> str:
    """Render the quotes artifact as Markdown with relative links to ``base``."""
    datos: dict = {
        "tema": tema,
        "tipo": "citas",
        "fecha": generado_en.strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    if modo == "libro" and documento_origen:
        datos["documento_origen"] = documento_origen
    frontmatter = yaml.safe_dump(datos, sort_keys=False, allow_unicode=True)

    lineas: List[str] = [
        f"---\n{frontmatter}---",
        "",
        f"# Citas: {tema}",
        "",
        f"Generado automáticamente el {generado_en.strftime('%Y-%m-%dT%H:%M:%SZ')}",
        "",
    ]
    for cita in citas:
        lineas.append(f"> {cita.texto}")
        lineas.append("")
        lineas.append(_enlace(cita, base))
        lineas.append("")
    return "\n".join(lineas).rstrip() + "\n"
