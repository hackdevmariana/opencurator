"""Pure query functions over an OpenCurator project.

Spec: openspec/changes/add-mcp-server/specs/core-query/spec.md
Spec: openspec/changes/add-search-stats/specs/core-query/spec.md
Spec: openspec/changes/add-note-command/specs/core-query/spec.md
Spec: openspec/changes/add-review-works/specs/core-query/spec.md
Spec: openspec/changes/add-link-command/specs/core-query/spec.md
Spec: openspec/changes/2026-12-09-add-detect-candidates/specs/core-query/spec.md
Spec: openspec/changes/2026-12-09-add-review-relations/specs/core-query/spec.md
Spec: openspec/changes/2026-12-09-add-remove-command/specs/core-query/spec.md
Spec: openspec/changes/2026-12-10-add-vigencia-tracing/specs/core-query/spec.md

All functions take ``base: Path`` as the project root and have no dependency
on Rich or Typer.
"""

from __future__ import annotations

import os
import re
import unicodedata
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, List, Literal, Optional, get_args

from core.generation.glossary import EntradaGlosario, PLACEHOLDER, parsear_glosario
from core.names import normalizar_autor
from schemas.documento import DocumentoMetadata, Nota, slugificar
from schemas.relacion import TIPOS_RELACION, Relacion
from schemas.revision import NIVELES_CONFIANZA_VERIFICACION

INBOX = "00_inbox"
DOCS = "10_docs"
META = "_meta"
CAMPOS_BUSQUEDA = {"texto", "tags", "conceptos", "autor"}
AUTOR_DESCONOCIDO = "desconocido"


def _valores_literal(campo: str) -> tuple[str, ...]:
    """Allowed values of an ``Optional[Literal[...]]`` field of ``Relacion``.

    Derived from the schema so the validation can never drift from it.
    """
    for tipo in get_args(Relacion.model_fields[campo].annotation):
        valores = get_args(tipo)
        if valores:
            return tuple(valores)
    return ()


ORIGENES_RELACION = _valores_literal("origen")
ESTADOS_RELACION = _valores_literal("estado")


@dataclass(frozen=True)
class ResumenDocumento:
    id: str
    titulo: str
    tipo: str
    estado_revision: str
    ruta_relativa: str


@dataclass(frozen=True)
class ObraResumen:
    id: str
    titulo: str
    autor_original: Optional[str]
    ruta: Path


@dataclass(frozen=True)
class ResultadoBusqueda:
    id: str
    titulo: str
    snippet: str


@dataclass(frozen=True)
class ParCandidato:
    origen: str  # id del documento origen
    destino: str  # id del documento destino
    señales: dict[str, Any]  # señales detectadas


@dataclass(frozen=True)
class ReferenciaEntrante:
    documento_origen: str
    tipo_referencia: Literal["relacion", "basado_en"]
    indice: int  # posición dentro de relaciones o basado_en


@dataclass(frozen=True)
class ResumenBorrado:
    id_borrado: str
    referencias_purgadas: int
    documentos_afectados: int


@dataclass(frozen=True)
class DocumentoVencido:
    id: str
    titulo: str
    fecha_verificacion: datetime
    dias_desde_verificacion: Optional[int]
    nivel_confianza: Optional[str]
    verificado_por: Optional[str]
    ruta_relativa: str


@dataclass(frozen=True)
class GlosarioEstadisticas:
    total_terminos: int
    definiciones_placeholder: int


@dataclass(frozen=True)
class Estadisticas:
    total: int
    por_directorio: dict[str, int]
    por_estado: dict[str, int]
    por_tipo: dict[str, int]
    autores: tuple[tuple[str, int], ...]
    conceptos: tuple[tuple[str, int], ...]
    tags: tuple[tuple[str, int], ...]
    glosario: GlosarioEstadisticas | None
    perfiles: int
    notas_totales: int
    relaciones_totales: int
    relaciones_por_tipo: dict[str, int]
    criterios_totales: int
    criterios_por_nivel: dict[str, int]
    vencidos: int
    vencidos_por_confianza: dict[str, int]


def rutas_documentos(base: Path) -> list[Path]:
    """Markdown files under ``00_inbox/`` and ``10_docs/`` of ``base``."""
    directorios = [base / INBOX, base / DOCS]
    if not any(directorio.is_dir() for directorio in directorios):
        raise FileNotFoundError(
            "No se encontraron '00_inbox/' ni '10_docs/'. Ejecuta 'oc init' primero."
        )
    return [
        archivo
        for directorio in directorios
        if directorio.is_dir()
        for archivo in sorted(directorio.glob("*.md"))
    ]


def _cargar_documento(ruta: Path) -> tuple[DocumentoMetadata, str] | None:
    """Return ``(metadata, body)`` or ``None`` when the file is invalid."""
    try:
        texto = ruta.read_text(encoding="utf-8")
        doc = DocumentoMetadata.desde_markdown(texto)
    except Exception:
        return None
    partes = texto.split("---", 2)
    cuerpo = partes[2].strip() if len(partes) >= 3 else ""
    return doc, cuerpo


def listar_documentos(
    base: Path, tipo: Optional[str] = None
) -> list[ResumenDocumento]:
    """Summaries of valid documents, ordered by id."""
    resumenes: List[ResumenDocumento] = []
    for ruta in rutas_documentos(base):
        cargado = _cargar_documento(ruta)
        if cargado is None:
            continue
        doc, _ = cargado
        if tipo is not None and doc.tipo != tipo:
            continue
        resumenes.append(
            ResumenDocumento(
                id=doc.id,
                titulo=doc.titulo,
                tipo=doc.tipo,
                estado_revision=doc.revision.estado,
                ruta_relativa=ruta.relative_to(base).as_posix(),
            )
        )
    return sorted(resumenes, key=lambda item: item.id)


def _normalizar_utc(momento: datetime) -> datetime:
    """Treat naive datetimes as UTC and normalize aware ones to UTC."""
    if momento.tzinfo is None:
        return momento.replace(tzinfo=timezone.utc)
    return momento.astimezone(timezone.utc)


def _instante(ahora: Optional[datetime]) -> datetime:
    """Reference instant for the validity queries (current UTC by default)."""
    return _normalizar_utc(ahora) if ahora is not None else datetime.now(timezone.utc)


def _resumen_vencido(
    base: Path, ruta: Path, doc: DocumentoMetadata, dias: Optional[int]
) -> DocumentoVencido:
    return DocumentoVencido(
        id=doc.id,
        titulo=doc.titulo,
        fecha_verificacion=doc.vigencia.fecha_verificacion,
        dias_desde_verificacion=dias,
        nivel_confianza=doc.vigencia.nivel_confianza,
        verificado_por=doc.vigencia.verificado_por,
        ruta_relativa=ruta.relative_to(base).as_posix(),
    )


def documentos_vencidos(
    base: Path, dias_max: int = 180, ahora: Optional[datetime] = None
) -> list[DocumentoVencido]:
    """Documents verified more than ``dias_max`` days ago (deterministic order).

    Only documents carrying ``vigencia.fecha_verificacion`` are considered;
    the rest are not "expired", just unverified. Order: days descending, id
    ascending.
    """
    referencia = _instante(ahora)
    vencidos: List[DocumentoVencido] = []
    for ruta in rutas_documentos(base):
        cargado = _cargar_documento(ruta)
        if cargado is None:
            continue
        doc, _ = cargado
        fecha = doc.vigencia.fecha_verificacion
        if fecha is None:
            continue
        dias = (referencia - _normalizar_utc(fecha)).days
        if dias > dias_max:
            vencidos.append(_resumen_vencido(base, ruta, doc, dias))
    return sorted(
        vencidos, key=lambda item: (-item.dias_desde_verificacion, item.id)
    )


def vigencia_caducada(
    base: Path, ahora: Optional[datetime] = None
) -> list[DocumentoVencido]:
    """Documents whose explicit ``vigencia.caduca_en`` is past (deterministic).

    Documents without ``caduca_en`` never appear. Order: days since
    verification descending with ``None`` last, then id ascending.
    """
    referencia = _instante(ahora)
    caducados: List[DocumentoVencido] = []
    for ruta in rutas_documentos(base):
        cargado = _cargar_documento(ruta)
        if cargado is None:
            continue
        doc, _ = cargado
        caduca = doc.vigencia.caduca_en
        if caduca is None or _normalizar_utc(caduca) > referencia:
            continue
        fecha = doc.vigencia.fecha_verificacion
        dias = None if fecha is None else (referencia - _normalizar_utc(fecha)).days
        caducados.append(_resumen_vencido(base, ruta, doc, dias))
    return sorted(
        caducados,
        key=lambda item: (
            item.dias_desde_verificacion is None,
            -(item.dias_desde_verificacion or 0),
            item.id,
        ),
    )



def _autores_compartidos(
    origen: DocumentoMetadata, destino: DocumentoMetadata
) -> list[str]:
    """Authors shared by both documents, in the origin's order and spelling."""
    if not origen.autor or not destino.autor:
        return []
    claves_destino = {
        clave
        for clave in (normalizar_autor(forma) for forma in destino.autor)
        if clave
    }
    compartidos: List[str] = []
    vistas: set[str] = set()
    for forma in origen.autor:
        if not forma:
            continue
        clave = normalizar_autor(forma)
        if not clave or clave in vistas or clave not in claves_destino:
            continue
        vistas.add(clave)
        compartidos.append(forma)
    return compartidos


def _valores_compartidos(origen: list[str], destino: list[str]) -> list[str]:
    """Exact-string intersection preserving the origin's order."""
    presentes = set(destino)
    compartidos: List[str] = []
    for valor in origen:
        if valor and valor in presentes and valor not in compartidos:
            compartidos.append(valor)
    return compartidos


def _cita_directa(
    origen: DocumentoMetadata, destino: DocumentoMetadata
) -> Optional[str]:
    """``"<citing> cita a <cited>"`` when a source cites the other title."""
    titulo_destino = slugificar(destino.titulo)
    if titulo_destino and any(
        fuente.titulo and slugificar(fuente.titulo) == titulo_destino
        for fuente in origen.fuentes
    ):
        return f"{origen.id} cita a {destino.id}"
    titulo_origen = slugificar(origen.titulo)
    if titulo_origen and any(
        fuente.titulo and slugificar(fuente.titulo) == titulo_origen
        for fuente in destino.fuentes
    ):
        return f"{destino.id} cita a {origen.id}"
    return None


def detectar_candidatos(base: Path) -> list[ParCandidato]:
    """Pairs of documents sharing authors, concepts, tags or citations.

    Every unordered pair is evaluated once, with ``origen`` being the document
    that comes first in ``listar_documentos`` order (by id). Only non-empty
    signals appear in ``señales`` and pairs without any signal are dropped.
    The result is ordered by (origen, destino). No LLM and no file writes.
    """
    documentos = [
        leer_metadatos(base, resumen.id) for resumen in listar_documentos(base)
    ]
    candidatos: List[ParCandidato] = []
    for indice, origen in enumerate(documentos):
        for destino in documentos[indice + 1 :]:
            if origen.id == destino.id:
                continue
            señales: dict[str, Any] = {}
            autores = _autores_compartidos(origen, destino)
            if autores:
                señales["autor_compartido"] = autores
            conceptos = _valores_compartidos(origen.conceptos, destino.conceptos)
            if conceptos:
                señales["conceptos_compartidos"] = conceptos
            tags = _valores_compartidos(origen.tags, destino.tags)
            if tags:
                señales["tags_compartidos"] = tags
            cita = _cita_directa(origen, destino)
            if cita:
                señales["cita_directa"] = cita
            if señales:
                candidatos.append(
                    ParCandidato(
                        origen=origen.id, destino=destino.id, señales=señales
                    )
                )
    return sorted(
        candidatos, key=lambda candidato: (candidato.origen, candidato.destino)
    )


def _es_candidato_ruta(arg: str) -> bool:
    """True when ``arg`` should be treated as a vigencia file-path candidate.

    A candidate is path-like (contains a path separator or ends with ``.md``,
    case-insensitive) AND resolves to an existing regular file. Relative paths
    are resolved against ``Path.cwd()``; symlinks are followed. Directories,
    broken symlinks and non-path-like arguments are not candidates (D2).
    """
    path_like = ("/" in arg) or (os.sep in arg) or arg.lower().endswith(".md")
    if not path_like:
        return False
    ruta = Path(arg)
    if not ruta.is_absolute():
        ruta = Path.cwd() / ruta
    return ruta.is_file()


def _resolver_ruta_candidata_vigencia(arg: str) -> Path:
    """Resolve a path-like candidate argument to an absolute ``Path``."""
    ruta = Path(arg)
    if not ruta.is_absolute():
        ruta = Path.cwd() / ruta
    return ruta


def _extraer_identidad_hint(ruta: Path) -> str | None:
    """Return the ``entidad`` frontmatter string for the E_NOTDOC hint, or ``None``.

    Defensive: any read/parse failure or non-string/empty ``entidad`` yields
    ``None`` so the caller falls back to the file stem (D4).
    """
    try:
        contenido = ruta.read_text(encoding="utf-8")
    except OSError:
        return None
    entidad = _entidad_frontmatter(contenido)
    if isinstance(entidad, str) and entidad.strip():
        return entidad.strip()
    return None


def _es_documento_vigencia_reconocido(base: Path, ruta: Path) -> bool:
    """True when ``ruta`` is a recognized managed vigencia document.

    Recognized only when it is a ``*.md`` file directly inside ``base/00_inbox``
    or ``base/10_docs`` (non-recursive, same managed set as vigencia) and its
    frontmatter parses as a valid ``DocumentoMetadata`` (D7).
    """
    resuelta = ruta.resolve()
    for directorio in (base / INBOX, base / DOCS):
        dir_resuelto = directorio.resolve()
        if resuelta.parent == dir_resuelto and resuelta.suffix.lower() == ".md":
            cargado = _cargar_documento(resuelta)
            return cargado is not None
    return False


def _esta_en_directorio_gestionado(base: Path, ruta: Path) -> bool:
    """True when ``ruta`` is directly inside a managed vigencia directory."""
    resuelta = ruta.resolve()
    for directorio in (base / INBOX, base / DOCS):
        if resuelta.parent == directorio.resolve():
            return True
    return False


def _resolver_documento(
    base: Path, id_o_nombre: str
) -> tuple[Path, DocumentoMetadata, str]:
    for ruta in rutas_documentos(base):
        cargado = _cargar_documento(ruta)
        if cargado is None:
            continue
        doc, cuerpo = cargado
        if doc.id == id_o_nombre or ruta.stem == id_o_nombre:
            return ruta, doc, cuerpo
    raise FileNotFoundError(f"No existe el documento '{id_o_nombre}'.")


def leer_documento(base: Path, id_o_nombre: str) -> tuple[DocumentoMetadata, str]:
    """Return ``(metadata, body)`` for a document resolved by id or stem."""
    _, doc, cuerpo = _resolver_documento(base, id_o_nombre)
    return doc, cuerpo


def leer_metadatos(base: Path, id_o_nombre: str) -> DocumentoMetadata:
    """Return validated metadata for a document resolved by id or stem."""
    _, doc, _ = _resolver_documento(base, id_o_nombre)
    return doc


def leer_notas(base: Path, id_o_nombre: str) -> list[Nota]:
    """Return the document's notes in stored order (``[]`` when it has none)."""
    _, doc, _ = _resolver_documento(base, id_o_nombre)
    return list(doc.notas)


def añadir_nota(base: Path, id_o_nombre: str, contenido: str) -> None:
    """Append a note with the current UTC timestamp, preserving the body."""
    if not contenido.strip():
        raise ValueError("El contenido de la nota no puede estar vacío.")
    ruta, doc, cuerpo = _resolver_documento(base, id_o_nombre)
    doc.notas.append(
        Nota(fecha=datetime.now(timezone.utc).isoformat(), contenido=contenido)
    )
    texto = doc.to_frontmatter()
    if cuerpo:
        texto += f"\n{cuerpo}\n"
    ruta.write_text(texto, encoding="utf-8")


def actualizar_vigencia(
    base: Path,
    id_o_nombre: str,
    *,
    fuente: Optional[str] = None,
    confianza: str = "medio",
    caduca_en: Optional[datetime] = None,
    verificado_por: str = "manual",
    ahora: Optional[datetime] = None,
) -> DocumentoMetadata:
    """Record a verification trace, preserving the Markdown body byte a byte.

    ``fuente_verificacion`` and ``caduca_en`` are only overwritten when their
    argument is given; the previous values survive otherwise. ``confianza`` is
    validated before any write. Path-like arguments that resolve to an existing
    regular file are handled as file paths in vigencia mode (spec:
    ``fix-verify-vigencia-paths``); ``_resolver_documento`` remains unchanged.
    """
    if confianza not in NIVELES_CONFIANZA_VERIFICACION:
        raise ValueError(
            "'confianza' inválida; valores permitidos: "
            + ", ".join(NIVELES_CONFIANZA_VERIFICACION)
        )
    if not verificado_por.strip():
        raise ValueError("'verificado_por' no puede estar vacío")
    if _es_candidato_ruta(id_o_nombre):
        ruta_candidata = _resolver_ruta_candidata_vigencia(id_o_nombre)
        if _es_documento_vigencia_reconocido(base, ruta_candidata):
            cargado = _cargar_documento(ruta_candidata.resolve())
            assert cargado is not None  # reconocido implica parseable
            doc, cuerpo = cargado
            ruta = ruta_candidata.resolve()
        elif _esta_en_directorio_gestionado(base, ruta_candidata):
            raise FileNotFoundError(
                f"'{id_o_nombre}' existe pero su frontmatter no es un documento válido."
            )
        else:
            identidad = _extraer_identidad_hint(ruta_candidata) or ruta_candidata.stem
            raise FileNotFoundError(
                f"'{id_o_nombre}' existe pero no es un documento de vigencia. "
                f'Para verificarlo usa: oc verify --entity "{identidad}"'
            )
    else:
        ruta, doc, cuerpo = _resolver_documento(base, id_o_nombre)
    cambios: dict[str, Any] = {
        "fecha_verificacion": _instante(ahora),
        "estado": "vigente",
        "nivel_confianza": confianza,
        "verificado_por": verificado_por,
    }
    if fuente is not None:
        cambios["fuente_verificacion"] = fuente
    if caduca_en is not None:
        cambios["caduca_en"] = caduca_en
    doc.vigencia = doc.vigencia.model_copy(update=cambios)
    texto = doc.to_frontmatter()
    if cuerpo:
        texto += f"\n{cuerpo}\n"
    ruta.write_text(texto, encoding="utf-8")
    return doc


def leer_relaciones(base: Path, id_o_nombre: str) -> list[Relacion]:
    """Return the document's relations in stored order (``[]`` when none)."""
    return list(leer_metadatos(base, id_o_nombre).relaciones)



def añadir_relacion(
    base: Path,
    origen: str,
    destino: str,
    tipo: str,
    nota: Optional[str] = None,
    origen_relacion: str = "manual",
    estado_relacion: str = "verificado",
) -> bool:
    """Append a typed link to ``origen``; ``False`` when it already exists.

    The destination is stored as its resolved id and the new relation carries
    the given ``origen_relacion``/``estado_relacion`` traceability (defaulting
    to ``manual``/``verificado``). Only the origin's frontmatter is rewritten;
    its Markdown body is preserved.
    """
    if origen_relacion not in ORIGENES_RELACION:
        raise ValueError(
            f"Origen de relación inválido: '{origen_relacion}'. "
            f"Usa: {', '.join(ORIGENES_RELACION)}."
        )
    if estado_relacion not in ESTADOS_RELACION:
        raise ValueError(
            f"Estado de relación inválido: '{estado_relacion}'. "
            f"Usa: {', '.join(ESTADOS_RELACION)}."
        )
    if tipo not in TIPOS_RELACION:
        raise ValueError(
            f"Tipo de relación inválido: '{tipo}'. "
            f"Usa: {', '.join(TIPOS_RELACION)}."
        )
    _, doc_destino, _ = _resolver_documento(base, destino)
    ruta, doc_origen, cuerpo = _resolver_documento(base, origen)
    if doc_origen.id == doc_destino.id:
        raise ValueError("Un documento no puede relacionarse consigo mismo.")
    if any(
        relacion.destino == doc_destino.id and relacion.tipo == tipo
        for relacion in doc_origen.relaciones
    ):
        return False
    doc_origen.relaciones.append(
        Relacion(
            destino=doc_destino.id,
            tipo=tipo,
            nota=nota,
            origen=origen_relacion,
            estado=estado_relacion,
        )
    )
    texto = doc_origen.to_frontmatter()
    if cuerpo:
        texto += f"\n{cuerpo}\n"
    ruta.write_text(texto, encoding="utf-8")
    return True


def referencias_entrantes(base: Path, id_o_nombre: str) -> list[ReferenciaEntrante]:
    """Relations and dependencies of other documents pointing at this one."""
    _, doc_objetivo, _ = _resolver_documento(base, id_o_nombre)
    referencias: list[ReferenciaEntrante] = []
    for archivo in rutas_documentos(base):
        cargado = _cargar_documento(archivo)
        if cargado is None:
            continue
        doc, _ = cargado
        for indice, relacion in enumerate(doc.relaciones):
            if relacion.destino == doc_objetivo.id:
                referencias.append(
                    ReferenciaEntrante(doc.id, "relacion", indice)
                )
        for indice, dependencia in enumerate(doc.basado_en):
            if dependencia.documento_id == doc_objetivo.id:
                referencias.append(
                    ReferenciaEntrante(doc.id, "basado_en", indice)
                )
    referencias.sort(
        key=lambda referencia: (
            referencia.documento_origen,
            referencia.tipo_referencia,
            referencia.indice,
        )
    )
    return referencias


def eliminar_documento(
    base: Path, id_o_nombre: str, cascade: bool = False
) -> ResumenBorrado:
    """Delete a document, optionally purging its incoming references.

    Without ``cascade`` the delete is refused (``ValueError``) while other
    documents still point at it. With ``cascade`` the affected frontmatters are
    rewritten first (bodies preserved) and the file is unlinked last. Chapters
    whose ``libro_original`` is the deleted id are left untouched.
    """
    ruta, doc, _ = _resolver_documento(base, id_o_nombre)
    referencias = referencias_entrantes(base, doc.id)
    if referencias and not cascade:
        documentos = len({referencia.documento_origen for referencia in referencias})
        raise ValueError(
            f"'{doc.id}' tiene {len(referencias)} referencias entrantes en "
            f"{documentos} documentos. Usa --cascade para purgarlas."
        )

    purgadas = 0
    afectados = 0
    if referencias:
        por_origen: dict[str, list[ReferenciaEntrante]] = {}
        for referencia in referencias:
            por_origen.setdefault(referencia.documento_origen, []).append(referencia)
        for origen_id, entrantes in por_origen.items():
            ruta_origen, doc_origen, cuerpo_origen = _resolver_documento(
                base, origen_id
            )
            if doc_origen.libro_original == doc.id:
                continue
            indices_relaciones = sorted(
                (
                    referencia.indice
                    for referencia in entrantes
                    if referencia.tipo_referencia == "relacion"
                ),
                reverse=True,
            )
            for indice in indices_relaciones:
                del doc_origen.relaciones[indice]
            indices_dependencias = sorted(
                (
                    referencia.indice
                    for referencia in entrantes
                    if referencia.tipo_referencia == "basado_en"
                ),
                reverse=True,
            )
            for indice in indices_dependencias:
                del doc_origen.basado_en[indice]
            texto = doc_origen.to_frontmatter()
            if cuerpo_origen:
                texto += f"\n{cuerpo_origen}\n"
            ruta_origen.write_text(texto, encoding="utf-8")
            purgadas += len(entrantes)
            afectados += 1

    ruta.unlink()
    return ResumenBorrado(doc.id, purgadas, afectados)


def listar_obras_por_autor(base: Path) -> dict[str, list[ObraResumen]]:
    """Works grouped by normalized author, ordered by author and title.

    Documents without ``autor`` (absent, empty or normalizing to an empty
    string) are grouped under ``desconocido`` with ``autor_original=None``.
    A multi-author document appears once under every normalized author.
    """
    grupos: dict[str, list[ObraResumen]] = {}
    for ruta in rutas_documentos(base):
        cargado = _cargar_documento(ruta)
        if cargado is None:
            continue
        doc, _ = cargado
        autores: list[str] = []
        claves_vistas: set[str] = set()
        for forma in doc.autor or []:
            clave = normalizar_autor(forma) if forma else ""
            if not clave or clave in claves_vistas:
                continue
            claves_vistas.add(clave)
            autores.append(forma)
        if not autores:
            grupos.setdefault(AUTOR_DESCONOCIDO, []).append(
                ObraResumen(
                    id=doc.id,
                    titulo=doc.titulo,
                    autor_original=None,
                    ruta=ruta,
                )
            )
            continue
        for forma in autores:
            grupos.setdefault(normalizar_autor(forma), []).append(
                ObraResumen(
                    id=doc.id,
                    titulo=doc.titulo,
                    autor_original=forma,
                    ruta=ruta,
                )
            )
    return {
        clave: sorted(obras, key=lambda obra: (obra.titulo.casefold(), obra.id))
        for clave, obras in sorted(grupos.items())
    }


def _normalizar_con_mapa(texto: str) -> tuple[str, list[int]]:
    """Casefolded, accent-stripped text plus a map to original indices."""
    normalizado: List[str] = []
    indices: List[int] = []
    for indice, caracter in enumerate(texto):
        descompuesto = unicodedata.normalize("NFD", caracter)
        for parte in descompuesto:
            if unicodedata.category(parte) == "Mn":
                continue
            for plegado in parte.casefold():
                normalizado.append(plegado)
                indices.append(indice)
    return "".join(normalizado), indices


def _snippet(texto: str, inicio: int, fin: int, radio: int = 100) -> str:
    desde = max(0, inicio - radio)
    hasta = min(len(texto), fin + radio)
    trozo = " ".join(texto[desde:hasta].split())
    if desde > 0:
        trozo = "…" + trozo
    if hasta < len(texto):
        trozo = trozo + "…"
    return trozo


def _texto_de_campo(doc: DocumentoMetadata, cuerpo: str, campo: str) -> str:
    if campo == "texto":
        partes = [doc.titulo, cuerpo]
        partes.extend(nota.contenido for nota in doc.notas)
        return "\n".join(partes)
    if campo == "tags":
        return "\n".join(doc.tags)
    if campo == "conceptos":
        return "\n".join(doc.conceptos)
    if campo == "autor":
        return "\n".join(doc.autor or [])
    raise ValueError(
        f"Campo de búsqueda inválido: '{campo}'. "
        "Usa: texto, tags, conceptos, autor."
    )


def buscar_documentos(
    base: Path, consulta: str, campo: str = "texto"
) -> list[ResultadoBusqueda]:
    """Find documents matching ``consulta`` in ``campo`` (case/accent insensitive)."""
    if campo not in CAMPOS_BUSQUEDA:
        raise ValueError(
            f"Campo de búsqueda inválido: '{campo}'. "
            "Usa: texto, tags, conceptos, autor."
        )

    aguja, _ = _normalizar_con_mapa(consulta)
    if not aguja:
        return []

    resultados: List[ResultadoBusqueda] = []
    for ruta in rutas_documentos(base):
        cargado = _cargar_documento(ruta)
        if cargado is None:
            continue
        doc, cuerpo = cargado
        haystack_original = _texto_de_campo(doc, cuerpo, campo)
        haystack, indices = _normalizar_con_mapa(haystack_original)
        posicion = haystack.find(aguja)
        if posicion == -1:
            continue
        fin_norm = posicion + len(aguja) - 1
        inicio_orig = indices[posicion]
        fin_orig = indices[fin_norm] + 1
        resultados.append(
            ResultadoBusqueda(
                id=doc.id,
                titulo=doc.titulo,
                snippet=_snippet(haystack_original, inicio_orig, fin_orig),
            )
        )
    return resultados


def leer_glosario(base: Path) -> list[EntradaGlosario]:
    """Glossary entries with the original term title and parsed definition."""
    ruta = base / META / "glosario.md"
    if not ruta.exists():
        raise FileNotFoundError(
            "No existe '_meta/glosario.md'. Ejecuta 'oc generate glossary' primero."
        )
    markdown = ruta.read_text(encoding="utf-8")
    definiciones = parsear_glosario(markdown)

    titulos_por_slug: dict[str, str] = {}
    for seccion in re.split(r"^### ", markdown, flags=re.MULTILINE)[1:]:
        lineas = seccion.splitlines()
        if not lineas:
            continue
        titulo = lineas[0].strip()
        if titulo:
            titulos_por_slug.setdefault(slugificar(titulo), titulo)

    entradas: List[EntradaGlosario] = []
    for clave, definicion in definiciones.items():
        entradas.append(
            EntradaGlosario(
                clave=clave,
                termino=titulos_por_slug.get(clave, clave),
                variantes=[],
                referencias=[],
                definicion=definicion or None,
            )
        )
    return entradas


def _entidad_frontmatter(contenido: str) -> Optional[str]:
    """Extrae la línea ``entidad:`` del frontmatter YAML inicial."""
    if not contenido.startswith("---"):
        return None
    partes = contenido.split("---", 2)
    if len(partes) < 3:
        return None
    bloque = partes[1]
    for linea in bloque.splitlines():
        if linea.lower().startswith("entidad:"):
            valor = linea.split(":", 1)[1].strip()
            if len(valor) >= 2 and valor[0] == valor[-1] and valor[0] in ('"', "'"):
                valor = valor[1:-1]
            return valor.strip() or None
    return None


def leer_perfil(base: Path, entidad_o_slug: str) -> Optional[str]:
    """Return profile markdown content, or ``None`` when it does not exist.

    Resuelve por slug exacto primero y, si no existe, por coincidencia de la
    entidad normalizada en el frontmatter de ``_meta/perfiles/``.
    """
    perfiles = base / META / "perfiles"
    slug = DocumentoMetadata.generar_id(entidad_o_slug)
    ruta = perfiles / f"{slug}.md"
    if ruta.exists():
        return ruta.read_text(encoding="utf-8")
    consulta_norm = normalizar_autor(entidad_o_slug)
    if not consulta_norm or not perfiles.is_dir():
        return None
    for candidato in sorted(perfiles.glob("*.md")):
        contenido = candidato.read_text(encoding="utf-8")
        entidad = _entidad_frontmatter(contenido)
        if entidad and normalizar_autor(entidad) == consulta_norm:
            return contenido
    return None


def _conteo_por_documento(valores: Iterable[str]) -> Counter[str]:
    """Count each non-empty value at most once (the caller passes one document)."""
    return Counter(valor for valor in dict.fromkeys(valores) if valor)


def _top(conteo: Counter[str], limite: int) -> tuple[tuple[str, int], ...]:
    """Rank by count descending and value ascending."""
    return tuple(
        sorted(conteo.items(), key=lambda item: (-item[1], item[0]))[:limite]
    )


def _estadisticas_autores(
    base: Path, resumenes: list[ResumenDocumento]
) -> tuple[tuple[str, int], ...]:
    """Group author variants with ``normalizar_autor`` over documents in route order."""
    grupos: dict[str, dict] = {}
    for indice, resumen in enumerate(resumenes):
        doc = leer_metadatos(base, resumen.id)
        for posicion, forma in enumerate(dict.fromkeys(doc.autor or [])):
            if not forma:
                continue
            clave = normalizar_autor(forma)
            if not clave:
                continue
            grupo = grupos.setdefault(
                clave, {"documentos": set(), "formas": Counter(), "primeras": {}}
            )
            grupo["documentos"].add(resumen.id)
            grupo["formas"][forma] += 1
            grupo["primeras"].setdefault(forma, (indice, posicion))

    filas: list[tuple[str, int]] = []
    for grupo in grupos.values():
        formas: Counter[str] = grupo["formas"]
        maxima = max(formas.values())
        candidatas = [forma for forma, veces in formas.items() if veces == maxima]
        etiqueta = min(candidatas, key=lambda forma: grupo["primeras"][forma])
        filas.append((etiqueta, len(grupo["documentos"])))
    return tuple(sorted(filas, key=lambda fila: (-fila[1], fila[0]))[:5])


def _estadisticas_glosario(base: Path) -> GlosarioEstadisticas | None:
    if not (base / META / "glosario.md").exists():
        return None
    entradas = leer_glosario(base)
    return GlosarioEstadisticas(
        total_terminos=len(entradas),
        definiciones_placeholder=sum(
            1 for entrada in entradas if (entrada.definicion or "").strip() == PLACEHOLDER
        ),
    )


def estadisticas(base: Path) -> Estadisticas:
    """Pure aggregate metrics for the OpenCurator project rooted at ``base``."""
    resumenes = listar_documentos(base)
    por_directorio = {INBOX: 0, DOCS: 0}
    for resumen in resumenes:
        directorio = resumen.ruta_relativa.partition("/")[0]
        if directorio in por_directorio:
            por_directorio[directorio] += 1

    conceptos: Counter[str] = Counter()
    tags: Counter[str] = Counter()
    notas_totales = 0
    relaciones: Counter[str] = Counter()
    criterios: Counter[str] = Counter()
    # listar_documentos orders by id; metrics that break ties by route order
    # need the original 00_inbox/ then 10_docs/ sequence.
    por_ruta = sorted(resumenes, key=lambda resumen: resumen.ruta_relativa)
    for resumen in por_ruta:
        doc = leer_metadatos(base, resumen.id)
        conceptos.update(_conteo_por_documento(doc.conceptos))
        tags.update(_conteo_por_documento(doc.tags))
        notas_totales += len(doc.notas)
        relaciones.update(relacion.tipo for relacion in doc.relaciones)
        if doc.tipo == "criterio" and doc.nivel is not None:
            criterios[doc.nivel] += 1

    perfiles_dir = base / META / "perfiles"
    perfiles = (
        sum(1 for _ in perfiles_dir.glob("*.md")) if perfiles_dir.is_dir() else 0
    )

    vencidos = documentos_vencidos(base)
    vencidos_por_confianza = Counter(
        resumen.nivel_confianza or "sin_verificar" for resumen in vencidos
    )

    return Estadisticas(
        total=len(resumenes),
        por_directorio=por_directorio,
        por_estado=dict(
            sorted(Counter(r.estado_revision for r in resumenes).items())
        ),
        por_tipo=dict(sorted(Counter(r.tipo for r in resumenes).items())),
        autores=_estadisticas_autores(base, por_ruta),
        conceptos=_top(conceptos, 10),
        tags=_top(tags, 10),
        glosario=_estadisticas_glosario(base),
        perfiles=perfiles,
        notas_totales=notas_totales,
        relaciones_totales=sum(relaciones.values()),
        relaciones_por_tipo=dict(
            sorted(relaciones.items(), key=lambda item: (-item[1], item[0]))
        ),
        criterios_totales=sum(criterios.values()),
        criterios_por_nivel=dict(
            sorted(criterios.items(), key=lambda item: (-item[1], item[0]))
        ),
        vencidos=len(vencidos),
        vencidos_por_confianza=dict(sorted(vencidos_por_confianza.items())),
    )
