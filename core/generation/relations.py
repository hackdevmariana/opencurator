"""LLM-assisted proposal of typed relations between documents.

Spec: openspec/changes/add-analyze-relations/specs/core-generation/spec.md
Spec: openspec/changes/2026-12-09-add-analyze-relations-candidates/specs/core-generation/spec.md
Spec: openspec/changes/2026-12-09-fix-relation-justification-titles/specs/core-generation/spec.md
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from core.generation.quotes import _extraer_items
from core.ingestion.llm_provider import LLMProvider
from core.query import (
    ParCandidato,
    leer_documento,
    leer_metadatos,
    leer_relaciones,
    listar_documentos,
)
from schemas.relacion import TIPOS_RELACION

PALABRAS_RESUMEN = 500


@dataclass(frozen=True)
class RelacionPropuesta:
    """A typed relation candidate produced by the LLM (never persisted)."""

    origen: str
    destino: str
    tipo: str
    justificacion: str
    confianza: float


def prompt_relaciones(documentos: list[tuple[str, str]]) -> str:
    """Build the Spanish prompt asking for a JSON array of relations."""
    ids = ", ".join(doc_id for doc_id, _ in documentos)
    listado = "\n".join(f"- {doc_id}: {resumen}" for doc_id, resumen in documentos)
    tipos = ", ".join(TIPOS_RELACION)
    return (
        "Dados estos documentos con sus resúmenes, identifica relaciones "
        "explícitas entre ellos.\n\n"
        f"Documentos válidos (los únicos permitidos como origen y destino): "
        f"{ids}.\n\n"
        "Para cada relación, indica: origen, destino, tipo (uno de: "
        f"{tipos}), justificación (1-2 frases) y confianza (0.0 a 1.0).\n\n"
        "Reglas:\n"
        "- origen y destino DEBEN ser exactamente uno de los ids listados "
        "arriba. No inventes documentos.\n"
        "- tipo DEBE ser exactamente una de las 7 palabras listadas. No "
        "inventes tipos.\n"
        "- Responde únicamente con un ARRAY JSON, incluso con una sola "
        "relación. Ejemplo:\n"
        '[{"origen": "alfa", "destino": "beta", "tipo": "apoya", '
        '"justificacion": "Comparten la misma tesis.", "confianza": 0.9}]\n'
        "- Si no hay relaciones válidas, devuelve [].\n\n"
        "Resumen de los documentos:\n"
        f"{listado}"
    )


def _señales_en_texto(señales: dict[str, object]) -> str:
    lineas: list[str] = []
    for clave, valor in señales.items():
        if isinstance(valor, list):
            lineas.append(f"{clave}: {', '.join(str(v) for v in valor)}")
        else:
            lineas.append(f"{clave}: {valor}")
    return "\n".join(lineas)


def prompt_candidato(candidato: ParCandidato, resumenes: dict[str, str]) -> str:
    """Build the Spanish prompt asking for one relation for a candidate pair."""
    tipos = ", ".join(TIPOS_RELACION)
    return (
        "Dados estos dos documentos:\n\n"
        f"Documento A ({candidato.origen}):\n{resumenes[candidato.origen]}\n\n"
        f"Documento B ({candidato.destino}):\n{resumenes[candidato.destino]}\n\n"
        "Señales detectadas:\n"
        f"{_señales_en_texto(candidato.señales)}\n\n"
        "¿Qué tipo de relación hay entre A y B?\n"
        f"Tipo: [{tipos}]\n"
        "Justificación: [1-2 frases]\n"
        "Confianza: [0.0 a 1.0]\n\n"
        "Devuelve JSON: {\"tipo\": \"...\", \"justificacion\": \"...\", \"confianza\": 0.85}\n"
        "- tipo DEBE ser exactamente una de las 7 palabras listadas. No inventes tipos.\n"
        "- Si no hay relación clara, devuelve {\"tipo\": \"\", \"justificacion\": \"\", \"confianza\": 0.0}."
    )


def analizar_relaciones(
    base: Path,
    llm: LLMProvider,
    min_confianza: float = 0.7,
    candidatos: list[ParCandidato] | None = None,
    progreso: Callable[[int, int], None] | None = None,
) -> list[RelacionPropuesta]:
    """Ask the LLM for relations and return only the valid, non-duplicate ones.

    Raises ``FileNotFoundError`` for a missing project, ``ValueError`` for an
    out-of-range threshold, unknown candidate ids, or an answer without
    recoverable JSON.
    """
    if not 0.0 <= min_confianza <= 1.0:
        raise ValueError(
            f"min_confianza inválido: {min_confianza}. "
            "Debe estar entre 0.0 y 1.0."
        )
    resumenes = listar_documentos(base)
    ids = {resumen.id for resumen in resumenes}

    if candidatos is not None:
        if not candidatos:
            return []
        desconocidos = sorted(
            {
                doc_id
                for candidato in candidatos
                for doc_id in (candidato.origen, candidato.destino)
                if doc_id not in ids
            }
        )
        if desconocidos:
            raise ValueError(
                "Candidatos con documentos inexistentes: "
                + ", ".join(desconocidos)
            )
        respuestas: list[tuple[str, str, str]] = []
        for indice, candidato in enumerate(candidatos, start=1):
            if progreso is not None:
                progreso(indice, len(candidatos))
            prompt = prompt_candidato(
                candidato,
                {
                    candidato.origen: _resumen_para_prompt(base, candidato.origen),
                    candidato.destino: _resumen_para_prompt(base, candidato.destino),
                },
            )
            respuestas.append((candidato.origen, candidato.destino, llm.generar(prompt)))
    else:
        if not resumenes:
            return []
        documentos = [
            (resumen.id, _resumen_para_prompt(base, resumen.id)) for resumen in resumenes
        ]
        respuestas = [("", "", llm.generar(prompt_relaciones(documentos)))]

    existentes: dict[str, set[tuple[str, str]]] = {}
    propuestas: list[RelacionPropuesta] = []
    vistos: set[tuple[str, str, str]] = set()
    titulos: dict[str, str] = {}
    for origen_cand, destino_cand, respuesta in respuestas:
        # In candidate mode the labels in the justification are rewritten to the
        # real titles; the whole-library answer has no known pair, so it is left
        # untouched.
        titulos_par: tuple[str, str] | None = None
        if origen_cand:
            titulos_par = (
                _titulo_documento(base, origen_cand, titulos),
                _titulo_documento(base, destino_cand, titulos),
            )
        for elemento in _extraer_items(respuesta):
            if titulos_par is not None and isinstance(elemento, dict):
                justificacion = elemento.get("justificacion")
                if isinstance(justificacion, str):
                    elemento = {
                        **elemento,
                        "justificacion": _reemplazar_documentos(
                            justificacion, titulos_par[0], titulos_par[1]
                        ),
                    }
            propuesta = _construir(elemento, origen_cand, destino_cand)
            if propuesta is None:
                continue
            if not 0.0 <= propuesta.confianza <= 1.0:
                continue
            if propuesta.confianza < min_confianza:
                continue
            if propuesta.tipo not in TIPOS_RELACION:
                continue
            if propuesta.origen not in ids or propuesta.destino not in ids:
                continue
            if propuesta.origen == propuesta.destino:
                continue
            clave = (propuesta.origen, propuesta.destino, propuesta.tipo)
            if clave in vistos:
                continue
            if propuesta.origen not in existentes:
                existentes[propuesta.origen] = {
                    (relacion.destino, relacion.tipo)
                    for relacion in leer_relaciones(base, propuesta.origen)
                }
            if (propuesta.destino, propuesta.tipo) in existentes[propuesta.origen]:
                continue
            vistos.add(clave)
            propuestas.append(propuesta)

    return sorted(propuestas, key=lambda p: (p.origen, p.destino, p.tipo))


def _resumen_para_prompt(base: Path, doc_id: str) -> str:
    doc, cuerpo = leer_documento(base, doc_id)
    if doc.resumen and doc.resumen.strip():
        return doc.resumen.strip()
    return " ".join(cuerpo.split()[:PALABRAS_RESUMEN])


def _reemplazar_documentos(texto: str, titulo_a: str, titulo_b: str) -> str:
    """Replace the literal ``Documento A``/``Documento B`` labels with titles.

    Case-sensitive, exact substitution (no regular expressions): only the exact
    labels written by the candidate prompt are rewritten, in order.
    """
    return texto.replace("Documento A", titulo_a).replace("Documento B", titulo_b)


def _titulo_documento(base: Path, doc_id: str, cache: dict[str, str]) -> str:
    """Return a document title, memoising per id (candidates repeat documents)."""
    if doc_id not in cache:
        cache[doc_id] = leer_metadatos(base, doc_id).titulo
    return cache[doc_id]


def _construir(
    elemento: object, origen_cand: str = "", destino_cand: str = ""
) -> RelacionPropuesta | None:
    if not isinstance(elemento, dict):
        return None
    try:
        # In candidate mode the pair comes from the candidate, not the answer.
        origen = origen_cand or elemento["origen"]
        destino = destino_cand or elemento["destino"]
        tipo = elemento["tipo"]
        justificacion = elemento["justificacion"]
        confianza = float(elemento["confianza"])
    except (KeyError, TypeError, ValueError):
        return None
    campos = (origen, destino, tipo, justificacion)
    if not all(isinstance(valor, str) and valor.strip() for valor in campos):
        return None
    return RelacionPropuesta(
        origen=origen.strip(),
        destino=destino.strip(),
        tipo=tipo.strip(),
        justificacion=justificacion.strip(),
        confianza=confianza,
    )
