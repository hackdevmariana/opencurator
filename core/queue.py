"""Cola de intenciones y generación de borradores de perfil.

Spec: openspec/changes/add-queue-command/specs/core-queue/spec.md
Spec: openspec/changes/add-queue-command/specs/perfil-schema/spec.md

Módulo de dominio: sin Rich, sin Typer y sin construcción de clientes LLM.
El LLM se inyecta como callable (``llm.generar(prompt)``) para que los tests
puedan mockearlo. La I/O queda acotada a las funciones de lectura/escritura
de la cola y de los borradores.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field, replace
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Callable, Dict, List, Optional, Sequence, Tuple

import yaml
from pydantic import ValidationError

from core.generation.profile_merger import _leer_perfil, _nombres
from core.ingestion.llm_provider import LLMProvider
from core.names import normalizar_autor
from schemas.documento import slugificar
from schemas.perfil import ObraDraft, PerfilDraft

ARCHIVO_COLA = Path("_meta") / "queue.md"
CARPETA_BORRADORES = Path("_meta") / "queue_drafts"
CARPETA_ERRORES = CARPETA_BORRADORES / "errors"
META_PERFILES = Path("_meta") / "perfiles"
CABECERA_COLA = "# Cola de intenciones\n\n"

TIPOS_COLA: Tuple[str, ...] = ("autor", "obra", "concepto")
ESTADOS_COLA: Tuple[str, ...] = (
    "pendiente",
    "procesado",
    "necesita_clarificación",
    "ya_existe",
    "error",
)
CLAVES_META: Tuple[str, ...] = (
    "contexto",
    "autor",
    "estado",
    "procesado",
    "borrador",
    "candidatos",
    "detalle",
)
ORDEN_META: Tuple[str, ...] = CLAVES_META

SEPARADOR_METAS = " — "
SEPARADOR_PARES = " · "

AVISO_GENERICO = (
    "<!--\n"
    "  Contenido generado por IA para exploración preliminar.\n"
    "  Verificar contra fuentes originales antes de citar o utilizar.\n"
    "  Estado: pendiente_revision\n"
    "-->"
)
AVISO_FJHSB = (
    "<!--\n"
    "  BORRADOR GENERADO POR IA PARA EXPLORACIÓN PRELIMINAR.\n"
    '  Según las Directrices FJHSB: "Los resúmenes generados mediante IA solo\n'
    "  podrán utilizarse para la exploración bibliográfica preliminar, nunca\n"
    "  como sustituto de la lectura e interpretación de las fuentes originales.\"\n"
    "  Estado: pendiente_revision\n"
    "-->"
)
PLACEHOLDER_REFERENCIAS = "_(pendiente de oc enrich-profiles)_"

_PATRON_LINEA = re.compile(r"^- \[([ x])\] \[([^\]]+)\] (.+)$")
_PATRON_META = re.compile(r"^([a-z_]+): (.+)$", re.DOTALL)
_FRONTERA_META = re.compile(
    r" · (?=(?:" + "|".join(CLAVES_META) + r"): )"
)


class ErrorInfraestructuraLLM(ValueError):
    """La llamada al LLM no pudo completarse (fallo de transporte/config)."""


class ErrorContenidoCola(ValueError):
    """Respuesta de LLM o borrador inválido: error de ítem, no fatal."""


@dataclass(frozen=True)
class ItemCola:
    """Un ítem parseado de ``_meta/queue.md``."""

    numero_linea: int
    marca: str
    tipo: str
    entidad: str
    metas: Dict[str, str]
    estado: str

    @property
    def contexto(self) -> Optional[str]:
        return self.metas.get("contexto")

    @property
    def autor(self) -> Optional[str]:
        return self.metas.get("autor")


@dataclass(frozen=True)
class ResultadoAdd:
    """Resultado de ``añadir_item``."""

    duplicado: bool
    linea: str
    creado: bool = False


@dataclass(frozen=True)
class ResultadoItemCola:
    """Transición aplicada a un ítem pendiente."""

    entidad: str
    tipo: str
    estado: str
    detalle: str = ""
    aviso: str = ""


@dataclass(frozen=True)
class ResultadoProcesoCola:
    """Resumen del procesado de la cola."""

    items: Tuple[ResultadoItemCola, ...] = ()

    @property
    def hubo_errores(self) -> bool:
        return any(item.estado == "error" for item in self.items)

    @property
    def procesados(self) -> int:
        return sum(1 for item in self.items if item.estado == "procesado")

    @property
    def ya_existe(self) -> int:
        return sum(1 for item in self.items if item.estado == "ya_existe")

    @property
    def clarificaciones(self) -> int:
        return sum(1 for item in self.items if item.estado == "necesita_clarificación")

    @property
    def errores(self) -> int:
        return sum(1 for item in self.items if item.estado == "error")


@dataclass(frozen=True)
class ResultadoRetype:
    """Resultado de ``cambiar_tipo``."""

    entidad: str
    tipo_anterior: str
    tipo_nuevo: str
    estado: str
    meta_autor_eliminada: Optional[str] = None
    duplicado_linea: Optional[str] = None

    @property
    def cambiado(self) -> bool:
        return self.duplicado_linea is None and self.tipo_anterior != self.tipo_nuevo

    @property
    def hubo_errores(self) -> bool:
        return any(item.estado == "error" for item in self.items)

    @property
    def procesados(self) -> int:
        return sum(1 for item in self.items if item.estado == "procesado")

    @property
    def ya_existe(self) -> int:
        return sum(1 for item in self.items if item.estado == "ya_existe")

    @property
    def clarificaciones(self) -> int:
        return sum(1 for item in self.items if item.estado == "necesita_clarificación")

    @property
    def errores(self) -> int:
        return sum(1 for item in self.items if item.estado == "error")


@dataclass
class _EstadoLineas:
    """Líneas crudas + ítems parseados, para reescribir solo líneas tocadas."""

    lineas: List[str]
    items: Dict[int, ItemCola] = field(default_factory=dict)


def clave_entidad(tipo: str, entidad: str) -> str:
    """Clave determinista de dedupe, reutilizando la normalización compartida."""
    if tipo not in TIPOS_COLA:
        raise ValueError(f"Tipo inválido '{tipo}'; valores permitidos: {', '.join(TIPOS_COLA)}")
    if tipo == "autor":
        return normalizar_autor(entidad)
    return slugificar(entidad)


def validar_entidad(entidad: str) -> str:
    """Valida la entidad para la gramática de la cola."""
    limpia = entidad.strip()
    if not limpia:
        raise ValueError("La entidad no puede estar vacía.")
    if SEPARADOR_METAS in limpia or "]" in limpia or "\n" in limpia:
        raise ValueError(
            f"La entidad '{entidad}' no puede contener ']', '{SEPARADOR_METAS}' ni saltos de línea."
        )
    return limpia


def validar_metas_texto(texto: str, nombre: str) -> str:
    """Valida un valor libre (contexto/detalle/custom_notice) para la cola."""
    valor = texto.strip()
    if not valor:
        raise ValueError(f"'{nombre}' no puede estar vacío.")
    if "\n" in valor or SEPARADOR_METAS in valor:
        raise ValueError(f"'{nombre}' no puede contener saltos de línea ni '{SEPARADOR_METAS}'.")
    return valor


def _derivar_estado(item: ItemCola) -> str:
    """Valida la combinación checkbox/metas y devuelve el estado canónico."""
    metas = item.metas
    estado = metas.get("estado")
    if "contexto" in metas:
        validar_metas_texto(metas["contexto"], "contexto")
    if "autor" in metas and item.tipo != "obra":
        raise ValueError(
            f"Línea {item.numero_linea}: 'autor' solo es válido en ítems de tipo 'obra'."
        )
    for clave in ("estado", "procesado", "borrador", "candidatos", "detalle"):
        if clave in metas and not metas[clave].strip():
            raise ValueError(f"Línea {item.numero_linea}: '{clave}' no puede estar vacío.")
    for clave in ("borrador", "candidatos", "detalle"):
        if clave in metas:
            validar_metas_texto(metas[clave], clave)
    if "candidatos" in metas and any(
        not candidato.strip()
        for candidato in metas["candidatos"].split(",")
    ):
        raise ValueError(f"Línea {item.numero_linea}: 'candidatos' contiene una entrada vacía.")
    if "procesado" in metas:
        try:
            date.fromisoformat(metas["procesado"])
        except ValueError as exc:
            raise ValueError(
                f"Línea {item.numero_linea}: 'procesado' debe ser una fecha ISO YYYY-MM-DD."
            ) from exc

    permitidas: Dict[str, Tuple[str, ...]] = {
        "pendiente": ("contexto", "autor"),
        "necesita_clarificación": ("contexto", "autor", "estado", "candidatos"),
        "error": ("contexto", "autor", "estado", "detalle"),
        "procesado": ("contexto", "autor", "procesado", "borrador"),
        "ya_existe": ("contexto", "autor", "estado", "procesado"),
    }
    if item.marca == " " and estado is None:
        estado = "pendiente"
    elif item.marca == " " and estado == "necesita_clarificación":
        if "candidatos" not in metas:
            raise ValueError(
                f"Línea {item.numero_linea}: 'necesita_clarificación' exige 'candidatos'."
            )
    elif item.marca == " " and estado == "error":
        if "detalle" not in metas:
            raise ValueError(f"Línea {item.numero_linea}: 'error' exige 'detalle'.")
    elif item.marca == "x" and estado is None:
        if "procesado" not in metas or "borrador" not in metas:
            raise ValueError(
                f"Línea {item.numero_linea}: 'procesado' exige 'procesado' y 'borrador'."
            )
        estado = "procesado"
    elif item.marca == "x" and estado == "ya_existe":
        if "procesado" not in metas:
            raise ValueError(
                f"Línea {item.numero_linea}: 'ya_existe' exige 'procesado'."
            )
    else:
        raise ValueError(
            f"Línea {item.numero_linea}: combinación inválida de checkbox y estado '{estado}'."
        )

    extra = set(metas) - set(permitidas[estado])
    if extra:
        raise ValueError(
            f"Línea {item.numero_linea}: metas no permitidas para '{estado}': "
            + ", ".join(sorted(extra))
        )
    return estado


def _parsear_linea(linea: str, numero: int) -> Optional[ItemCola]:
    if not linea.strip() or linea.lstrip().startswith("#"):
        return None
    match = _PATRON_LINEA.match(linea)
    if not match:
        raise ValueError(
            f"Línea {numero} de '{ARCHIVO_COLA}' no cumple la gramática: {linea!r}"
        )
    marca, tipo, resto = match.groups()
    if tipo not in TIPOS_COLA:
        raise ValueError(
            f"Línea {numero}: tipo '{tipo}' inválido; valores permitidos: {', '.join(TIPOS_COLA)}"
        )
    if SEPARADOR_METAS in resto:
        entidad_cruda, metas_crudas = resto.split(SEPARADOR_METAS, 1)
        segmentos = _FRONTERA_META.split(metas_crudas)
        metas: Dict[str, str] = {}
        for segmento in segmentos:
            par = _PATRON_META.match(segmento)
            if not par or par.group(1) not in CLAVES_META:
                raise ValueError(
                    f"Línea {numero}: meta inválida {segmento!r} en '{ARCHIVO_COLA}'"
                )
            clave, valor = par.group(1), par.group(2).strip()
            if clave in metas:
                raise ValueError(f"Línea {numero}: meta duplicada '{clave}'.")
            metas[clave] = valor
    else:
        entidad_cruda, metas = resto, {}
    entidad = entidad_cruda.strip()
    if not entidad or "]" in entidad:
        raise ValueError(f"Línea {numero}: entidad inválida en {linea!r}")
    item = ItemCola(
        numero_linea=numero,
        marca=marca,
        tipo=tipo,
        entidad=entidad,
        metas=metas,
        estado="pendiente",
    )
    return replace(item, estado=_derivar_estado(item))


def _leer_estado_lineas(ruta: Path) -> _EstadoLineas:
    if not ruta.is_file():
        return _EstadoLineas(lineas=[])
    texto = ruta.read_text(encoding="utf-8")
    lineas = texto.splitlines(keepends=True)
    crudas = [linea.rstrip("\r\n") for linea in lineas]
    estado = _EstadoLineas(lineas=lineas)
    for indice, linea in enumerate(crudas):
        item = _parsear_linea(linea, indice + 1)
        if item is not None:
            estado.items[indice] = item
    return estado


def leer_items(ruta_proyecto: Path = Path(".")) -> List[ItemCola]:
    """Lee ``_meta/queue.md`` devolviendo los ítems en orden de archivo."""
    estado = _leer_estado_lineas(ruta_proyecto / ARCHIVO_COLA)
    return [estado.items[i] for i in sorted(estado.items)]


def serializar_item(item: ItemCola) -> str:
    """Serializa un ítem en la gramática canónica (sin salto final)."""
    marca = "x" if item.estado in ("procesado", "ya_existe") else " "
    metas = dict(item.metas)
    if item.estado in ("necesita_clarificación", "error", "ya_existe"):
        metas["estado"] = item.estado
    elif "estado" in metas:
        del metas["estado"]
    if item.estado == "procesado" and "procesado" not in metas:
        metas["procesado"] = date.today().isoformat()
    pares = [f"{clave}: {metas[clave]}" for clave in ORDEN_META if clave in metas]
    resultado = f"- [{marca}] [{item.tipo}] {item.entidad}"
    if pares:
        resultado += SEPARADOR_METAS + SEPARADOR_PARES.join(pares)
    return resultado


def _fin_linea(linea: str) -> str:
    if linea.endswith("\r\n"):
        return "\r\n"
    if linea.endswith("\n"):
        return "\n"
    return ""


def _escribir_estado(ruta: Path, estado: _EstadoLineas) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text("".join(estado.lineas), encoding="utf-8")


def _actualizar_linea(ruta: Path, estado: _EstadoLineas, indice: int, item: ItemCola) -> None:
    estado.lineas[indice] = serializar_item(item) + _fin_linea(estado.lineas[indice])
    _escribir_estado(ruta, estado)


def _valor_meta_seguro(valor: str) -> str:
    """Evita que un mensaje de error rompa la gramática de la línea."""
    return " ".join(
        valor.replace(SEPARADOR_METAS, " - ")
        .replace(SEPARADOR_PARES, " / ")
        .split()
    )


def _item_con_estado(item: ItemCola, estado_nuevo: str, **metas: str) -> ItemCola:
    nuevas = dict(item.metas)
    nuevas.pop("estado", None)
    for clave, valor in metas.items():
        nuevas[clave] = (
            _valor_meta_seguro(valor)
            if clave in ("detalle", "candidatos", "borrador")
            else valor
        )
    return replace(item, estado=estado_nuevo, metas=nuevas)


def clave_para_dedupe(item: ItemCola) -> Tuple[str, str]:
    return item.tipo, clave_entidad(item.tipo, item.entidad)


def añadir_item(
    ruta_proyecto: Path = Path("."),
    *,
    tipo: str,
    entidad: str,
    contexto: Optional[str] = None,
    autor: Optional[str] = None,
) -> ResultadoAdd:
    """Añade un ítem pendiente a ``_meta/queue.md`` (sin duplicar activos)."""
    if tipo not in TIPOS_COLA:
        raise ValueError(
            f"Tipo '{tipo}' inválido; valores permitidos: {', '.join(TIPOS_COLA)}"
        )
    if autor is not None and tipo != "obra":
        raise ValueError("'--autor' solo es válido con '--tipo obra'.")
    entidad_limpia = validar_entidad(entidad)
    contexto_limpio = validar_metas_texto(contexto, "contexto") if contexto else None
    autor_limpio = validar_entidad(autor) if autor else None

    ruta = ruta_proyecto / ARCHIVO_COLA
    estado = _leer_estado_lineas(ruta)
    clave = (tipo, clave_entidad(tipo, entidad_limpia))
    for item_existente in estado.items.values():
        if clave_para_dedupe(item_existente) == clave and item_existente.estado in (
            "pendiente",
            "necesita_clarificación",
        ):
            return ResultadoAdd(duplicado=True, linea=serializar_item(item_existente))

    metas: Dict[str, str] = {}
    if contexto_limpio:
        metas["contexto"] = contexto_limpio
    if autor_limpio:
        metas["autor"] = autor_limpio
    nuevo = ItemCola(
        numero_linea=len(estado.lineas) + 1,
        marca=" ",
        tipo=tipo,
        entidad=entidad_limpia,
        metas=metas,
        estado="pendiente",
    )
    linea_serializada = serializar_item(nuevo)
    creado = not ruta.is_file()
    if creado:
        estado.lineas = [CABECERA_COLA]
    elif estado.lineas and not estado.lineas[-1].endswith("\n"):
        estado.lineas[-1] += "\n"
    estado.lineas.append(linea_serializada + "\n")
    _escribir_estado(ruta, estado)
    return ResultadoAdd(duplicado=False, linea=linea_serializada, creado=creado)


def _indice_a_fila(estado: _EstadoLineas, indice: int) -> int:
    """Convierte el índice 1-based de ``list`` al índice de ``estado.lineas``."""
    filas = sorted(estado.items)
    if indice <= 0 or indice > len(filas):
        raise ValueError(
            f"Índice {indice} fuera de rango (la cola tiene {len(filas)} ítem(s))."
        )
    return filas[indice - 1]


def eliminar_item(ruta_proyecto: Path = Path("."), indice: int = 0) -> ItemCola:
    """Elimina el ítem en la posición 1-based de ``list``.

    Spec: openspec/changes/add-queue-remove-clear/specs/core-queue/spec.md
    Preserva byte-stable el header, comentarios, blancos y líneas no objetivo.
    Nunca elimina borradores ni perfiles.
    """
    ruta = ruta_proyecto / ARCHIVO_COLA
    estado = _leer_estado_lineas(ruta)
    fila = _indice_a_fila(estado, indice)
    item = estado.items[fila]
    del estado.lineas[fila]
    _escribir_estado(ruta, estado)
    return item


def _quitar_meta_de_linea(linea: str, clave: str, valor: str) -> str:
    """Elimina un segmento de meta preservando el resto de la línea byte a byte."""
    fin = _fin_linea(linea)
    cuerpo = linea[: len(linea) - len(fin)] if fin else linea
    token = f"{SEPARADOR_PARES}{clave}: {valor}"
    if token in cuerpo:
        return cuerpo.replace(token, "", 1) + fin
    token_first = f"{SEPARADOR_METAS}{clave}: {valor}"
    if cuerpo.endswith(token_first):
        return cuerpo[: -len(token_first)] + fin
    if token_first + SEPARADOR_PARES in cuerpo:
        return cuerpo.replace(token_first + SEPARADOR_PARES, SEPARADOR_METAS, 1) + fin
    # Fallback defensivo: no debería ocurrir para líneas parseadas.
    return cuerpo + fin


def cambiar_tipo(
    ruta_proyecto: Path = Path("."),
    *,
    indice: int = 0,
    nuevo_tipo: str,
) -> ResultadoRetype:
    """Cambia el tipo de un ítem de la cola (índice 1-based como `list`).

    Spec: openspec/changes/add-queue-retype/specs/core-queue/spec.md
    Edición mínima: solo el token `[tipo]` (y remoción de meta `autor` en
    obra->autor). Preserva byte-stable el resto de la línea y las demás líneas.
    No toca _meta/queue_drafts/ ni _meta/perfiles/. Sin LLM/config.
    """
    if nuevo_tipo not in TIPOS_COLA:
        raise ValueError(
            f"Tipo '{nuevo_tipo}' inválido; valores permitidos: {', '.join(TIPOS_COLA)}"
        )

    ruta = ruta_proyecto / ARCHIVO_COLA
    estado = _leer_estado_lineas(ruta)
    fila = _indice_a_fila(estado, indice)
    item = estado.items[fila]

    if item.tipo == nuevo_tipo:
        return ResultadoRetype(
            entidad=item.entidad,
            tipo_anterior=item.tipo,
            tipo_nuevo=nuevo_tipo,
            estado=item.estado,
        )

    clave_nueva = (nuevo_tipo, clave_entidad(nuevo_tipo, item.entidad))
    for i, otro in estado.items.items():
        if i == fila:
            continue
        if clave_para_dedupe(otro) == clave_nueva and otro.estado in (
            "pendiente",
            "necesita_clarificación",
        ):
            return ResultadoRetype(
                entidad=item.entidad,
                tipo_anterior=item.tipo,
                tipo_nuevo=nuevo_tipo,
                estado=item.estado,
                duplicado_linea=serializar_item(otro),
            )

    linea = estado.lineas[fila]
    prefijo = f"- [{item.marca}] "
    if not linea.startswith(prefijo + f"[{item.tipo}]"):
        # Fallback defensivo para líneas parseadas con forma inesperada.
        linea_nueva = linea.replace(f"[{item.tipo}]", f"[{nuevo_tipo}]", 1)
    else:
        linea_nueva = prefijo + f"[{nuevo_tipo}]" + linea[len(prefijo) + len(f"[{item.tipo}]") :]

    autor_eliminado: Optional[str] = None
    # La meta 'autor' solo es válida en ítems de tipo obra (gramática). Al salir
    # de obra hacia cualquier otro tipo hay que eliminarla para que la línea parsee.
    if item.tipo == "obra" and nuevo_tipo != "obra" and "autor" in item.metas:
        autor_eliminado = item.metas["autor"]
        linea_nueva = _quitar_meta_de_linea(linea_nueva, "autor", autor_eliminado)

    estado.lineas[fila] = linea_nueva
    _escribir_estado(ruta, estado)
    return ResultadoRetype(
        entidad=item.entidad,
        tipo_anterior=item.tipo,
        tipo_nuevo=nuevo_tipo,
        estado=item.estado,
        meta_autor_eliminada=autor_eliminado,
    )


def limpiar_cola(
    ruta_proyecto: Path = Path("."),
    estados: Optional[Sequence[str]] = None,
) -> int:
    """Elimina los ítems cuyo estado pertenece a ``estados`` (``None`` = todos).

    Spec: openspec/changes/add-queue-remove-clear/specs/core-queue/spec.md
    Devuelve el número de líneas eliminadas; si no hay coincidencias no escribe.
    """
    if estados is not None:
        invalidos = [estado for estado in estados if estado not in ESTADOS_COLA]
        if invalidos:
            raise ValueError(
                f"Estado(s) inválido(s): {', '.join(invalidos)}; "
                f"válidos: {', '.join(ESTADOS_COLA)}"
            )
    ruta = ruta_proyecto / ARCHIVO_COLA
    estado = _leer_estado_lineas(ruta)
    objetivo = set(estados) if estados is not None else set(ESTADOS_COLA)
    a_borrar = {
        fila
        for fila, item in estado.items.items()
        if item.estado in objetivo
    }
    if not a_borrar:
        return 0
    estado.lineas = [
        linea for indice, linea in enumerate(estado.lineas) if indice not in a_borrar
    ]
    _escribir_estado(ruta, estado)
    return len(a_borrar)


# --- Detección de perfiles existentes (normalización compartida) ---


def perfil_existe(ruta_proyecto: Path, tipo: str, entidad: str) -> bool:
    """Comprueba si la entidad ya tiene perfil en ``_meta/perfiles/``.

    Delega en ``normalizar_autor`` / ``_nombres`` (merge-profiles) para autores
    y en ``slugificar`` para obras y conceptos. No invoca al LLM.
    """
    perfiles = ruta_proyecto / META_PERFILES
    if not perfiles.is_dir():
        return False
    slug = slugificar(entidad)
    if slug and (perfiles / f"{slug}.md").is_file():
        return True
    for ruta in sorted(perfiles.glob("*.md"), key=lambda r: r.name):
        try:
            perfil = _leer_perfil(ruta)
        except (OSError, ValueError, yaml.YAMLError):
            continue
        if tipo == "autor":
            clave = normalizar_autor(entidad)
            if clave and clave in _nombres(perfil):
                return True
        elif slug and slugificar(perfil.entidad) == slug:
            return True
    return False


# --- Generación de borradores (LLM inyectado) ---


def _llamar_llm(llm: LLMProvider, prompt: str) -> str:
    try:
        return llm.generar(prompt)
    except Exception as exc:
        raise ErrorInfraestructuraLLM(str(exc)) from exc


def _extraer_json(respuesta: str, que: str) -> dict:
    limpio = respuesta.strip()
    if limpio.startswith("```"):
        limpio = "\n".join(l for l in limpio.splitlines() if not l.strip().startswith("```")).strip()
    inicio, fin = limpio.find("{"), limpio.rfind("}")
    if inicio == -1 or fin == -1 or fin < inicio:
        raise ErrorContenidoCola(f"La respuesta del LLM no contiene un JSON de {que}.")
    try:
        datos = json.loads(limpio[inicio : fin + 1])
    except json.JSONDecodeError as exc:
        raise ErrorContenidoCola(f"La respuesta del LLM no es JSON válido de {que}.") from exc
    if not isinstance(datos, dict):
        raise ErrorContenidoCola(f"La respuesta del LLM no es un objeto JSON de {que}.")
    return datos


def prompt_resolucion(item: ItemCola) -> str:
    """Prompt fase 1: proponer entidad resuelta y candidatos."""
    contexto = f"\nContexto del curador: {item.contexto}" if item.contexto else ""
    return (
        "Resuelve la identidad de una entidad para un catálogo de conocimiento.\n"
        f"Tipo: {item.tipo}\n"
        f"Nombre anotado: {item.entidad}{contexto}\n\n"
        "Usa tu conocimiento general y el contexto para desambiguar nombres "
        'cortos o ambiguos (p. ej. "Murray" puede ser Charles Murray o Murray '
        "Rothbard). Si no puedes decidir con seguridad, propone los candidatos "
        'plausibles y marca confianza "baja" o "media".\n\n'
        "Responde SOLO con un JSON válido, sin texto adicional:\n"
        '{"entidad_resuelta": "Nombre canónico", '
        '"candidatos": ["Candidato 1", "Candidato 2"], '
        '"confianza": "alta|media|baja"}'
    )


def prompt_borrador(entidad: str, tipo: str, autor: Optional[str], contexto: Optional[str]) -> str:
    """Prompt fase 2: proponer secciones del borrador desde conocimiento general."""
    contexto_txt = f"\nContexto: {contexto}" if contexto else ""
    autor_txt = f"\nAutor de la obra: {autor}" if autor else ""
    return (
        f"Propón un borrador preliminar en español sobre {tipo} '{entidad}'."
        f"{autor_txt}{contexto_txt}\n\n"
        "Puedes usar tu conocimiento general; está explícitamente permitido "
        "porque este borrador es solo para exploración preliminar y será "
        "verificado por un humano contra las fuentes originales.\n\n"
        "Responde SOLO con un JSON válido, sin texto adicional, con esta forma exacta:\n"
        '{"resumen": "párrafo breve", '
        '"ideas_clave": ["idea 1", "idea 2"], '
        '"obras": [{"titulo": "Obra"}], '
        '"variantes": ["forma alternativa"]}'
    )


@dataclass(frozen=True)
class _Resolucion:
    entidad: str
    candidatos: Tuple[str, ...]
    ambigua: bool


def _parsear_resolucion(respuesta: str, tipo: str = "autor") -> _Resolucion:
    """Parsea la respuesta JSON de la fase 1 y deduplica candidatos canónicamente.

    Spec: openspec/changes/fix-queue-candidatos/specs/core-queue/spec.md
    (process MUST resolve ambiguity explicitly and persist clarification state).
    Reutiliza ``clave_entidad`` (normalizar_autor / slugificar) en lugar de
    inventar una tercera normalización; conserva el primer nombre de cada clave.
    """
    datos = _extraer_json(respuesta, "resolución")
    resuelta = str(datos.get("entidad_resuelta") or "").strip()
    crudos = datos.get("candidatos") or []
    if not isinstance(crudos, list) or any(not isinstance(c, str) for c in crudos):
        raise ErrorContenidoCola("'candidatos' debe ser una lista de strings.")
    por_clave: Dict[str, str] = {}
    for crudo in crudos:
        limpio = crudo.strip()
        if not limpio:
            continue
        clave = clave_entidad(tipo, limpio) or limpio.casefold()
        if clave not in por_clave:
            por_clave[clave] = limpio
    candidatos = tuple(por_clave.values())
    confianza = str(datos.get("confianza") or "baja").strip().lower()
    if confianza not in ("alta", "media", "baja"):
        raise ErrorContenidoCola("'confianza' debe ser alta, media o baja.")
    if confianza == "alta" and resuelta:
        return _Resolucion(resuelta, candidatos, False)
    if len(candidatos) > 1:
        return _Resolucion(resuelta, candidatos, True)
    unica = resuelta or (candidatos[0] if candidatos else "")
    if not unica:
        raise ErrorContenidoCola("La resolución no propone ninguna entidad.")
    return _Resolucion(unica, candidatos, False)


def resolver_entidad(llm: LLMProvider, item: ItemCola) -> _Resolucion:
    """Fase 1: resolver identidad y candidatos con el LLM."""
    return _parsear_resolucion(_llamar_llm(llm, prompt_resolucion(item)), item.tipo)


def renderizar_aviso(
    framework: str, custom_notice: Optional[str] = None, no_compliance: bool = False
) -> str:
    """Devuelve el comentario HTML de cumplimiento, o ``""`` si se suprime."""
    if no_compliance or framework == "none":
        return "" if no_compliance else AVISO_GENERICO
    if framework == "fjhsb":
        return AVISO_FJHSB
    if framework == "custom":
        if not custom_notice or not custom_notice.strip():
            raise ValueError("'compliance.custom_notice' es obligatorio para framework 'custom'.")
        if "-->" in custom_notice:
            raise ValueError("'compliance.custom_notice' no puede contener '-->'.")
        return "<!--\n  " + custom_notice.strip() + "\n-->"
    raise ValueError(
        f"'compliance.framework' inválido '{framework}'; valores permitidos: none, fjhsb, custom"
    )


def renderizar_cuerpo_borrador(
    resumen: str,
    ideas_clave: Sequence[str],
    obras: Sequence[str],
    aviso: str,
) -> str:
    """Compone el cuerpo Markdown del borrador."""
    partes: List[str] = []
    if aviso:
        partes.append(aviso)
    partes.append("## Resumen\n\n" + resumen.strip())
    ideas_bloque = "\n".join(f"- {idea.strip()}" for idea in ideas_clave if idea.strip())
    partes.append("## Ideas clave / Contribuciones\n\n" + (ideas_bloque or "_(sin ideas registradas)_"))
    obras_bloque = "\n".join(f"- {obra.strip()}" for obra in obras if obra.strip())
    partes.append("## Obras mencionadas\n\n" + (obras_bloque or "_(sin obras registradas)_"))
    partes.append("## Referencias\n\n" + PLACEHOLDER_REFERENCIAS)
    return "\n\n".join(partes) + "\n"


def _guardar_crudo_error(ruta_proyecto: Path, entidad: str, crudo: str) -> Path:
    slug = slugificar(entidad) or "sin-entidad"
    directorio = ruta_proyecto / CARPETA_ERRORES
    directorio.mkdir(parents=True, exist_ok=True)
    destino = directorio / f"{slug}.md"
    destino.write_text(crudo, encoding="utf-8")
    return destino


def _validar_secciones(datos: dict) -> Tuple[str, List[str], List[str], List[str]]:
    resumen = str(datos.get("resumen") or "").strip()
    if not resumen:
        raise ErrorContenidoCola("El borrador del LLM no incluye 'resumen'.")
    for clave in ("ideas_clave", "variantes"):
        valor = datos.get(clave) or []
        if not isinstance(valor, list) or any(not isinstance(x, str) for x in valor):
            raise ErrorContenidoCola(f"'{clave}' debe ser una lista de strings.")
    obras_crudas = datos.get("obras") or []
    if not isinstance(obras_crudas, list):
        raise ErrorContenidoCola("'obras' debe ser una lista.")
    titulos: List[str] = []
    for obra in obras_crudas:
        if isinstance(obra, str):
            titulo = obra.strip()
        elif isinstance(obra, dict):
            titulo = str(obra.get("titulo") or "").strip()
        else:
            raise ErrorContenidoCola("Cada obra debe ser un string o un objeto con 'titulo'.")
        if titulo:
            titulos.append(titulo)
    return (
        resumen,
        [x.strip() for x in (datos.get("ideas_clave") or []) if x.strip()],
        titulos,
        [x.strip() for x in (datos.get("variantes") or []) if x.strip()],
    )


def procesar_cola(
    ruta_proyecto: Path = Path("."),
    *,
    llm: LLMProvider,
    framework: str = "none",
    custom_notice: Optional[str] = None,
    no_compliance: bool = False,
    no_input: bool = False,
    interactivo: bool = False,
    elegir_candidato: Optional[Callable[[str, Sequence[str]], Optional[str]]] = None,
) -> ResultadoProcesoCola:
    """Procesa los ítems ``pendiente`` de la cola (solo con ``--apply``).

    Los fallos de contenido de un ítem se aíslan en ``errors/<slug>.md`` y el
    lote continúa. Los fallos de infraestructura del LLM abortan con
    ``ErrorInfraestructuraLLM`` dejando el ítem actual ``pendiente``.
    """
    ruta = ruta_proyecto / ARCHIVO_COLA
    estado = _leer_estado_lineas(ruta)
    if not estado.items:
        return ResultadoProcesoCola()

    # validar config de compliance antes de cualquier llamada al LLM
    renderizar_aviso(framework, custom_notice, no_compliance)

    resultados: List[ResultadoItemCola] = []
    hoy = date.today().isoformat()
    for indice in sorted(estado.items):
        item = estado.items[indice]
        if item.estado != "pendiente":
            continue

        # 1. existencia antes del LLM (coincidencia directa)
        if perfil_existe(ruta_proyecto, item.tipo, item.entidad):
            _actualizar_linea(
                ruta, estado, indice, _item_con_estado(item, "ya_existe", procesado=hoy)
            )
            resultados.append(ResultadoItemCola(item.entidad, item.tipo, "ya_existe"))
            continue

        # 2. resolución (fase 1, una sola llamada)
        crudo: Optional[str] = None
        try:
            crudo = _llamar_llm(llm, prompt_resolucion(item))
            resolucion = _parsear_resolucion(crudo, item.tipo)
        except ErrorInfraestructuraLLM:
            raise
        except ErrorContenidoCola as exc:
            _guardar_crudo_error(ruta_proyecto, item.entidad, crudo or str(exc))
            _actualizar_linea(
                ruta, estado, indice, _item_con_estado(item, "error", detalle=str(exc))
            )
            resultados.append(ResultadoItemCola(item.entidad, item.tipo, "error", str(exc)))
            continue

        if resolucion.ambigua:
            elegida: Optional[str] = None
            if interactivo and not no_input and elegir_candidato is not None:
                propuesta = elegir_candidato(item.entidad, resolucion.candidatos)
                if propuesta in resolucion.candidatos:
                    elegida = propuesta
            if elegida is None:
                _actualizar_linea(
                    ruta,
                    estado,
                    indice,
                    _item_con_estado(
                        item,
                        "necesita_clarificación",
                        candidatos=", ".join(resolucion.candidatos),
                    ),
                )
                resultados.append(
                    ResultadoItemCola(
                        item.entidad, item.tipo, "necesita_clarificación", "Ambigüedad"
                    )
                )
                continue
            entidad_resuelta = elegida
        else:
            entidad_resuelta = (
                resolucion.entidad
                or (resolucion.candidatos[0] if resolucion.candidatos else item.entidad)
            )

        # 3. existencia tras resolución (sin LLM de borrador)
        if perfil_existe(ruta_proyecto, item.tipo, entidad_resuelta):
            _actualizar_linea(
                ruta, estado, indice, _item_con_estado(item, "ya_existe", procesado=hoy)
            )
            resultados.append(ResultadoItemCola(item.entidad, item.tipo, "ya_existe"))
            continue

        # 4. colisión de borrador (nunca sobrescribir)
        slug = slugificar(entidad_resuelta) or "sin-entidad"
        rel_borrador = (CARPETA_BORRADORES / f"{slug}.md").as_posix()
        ruta_borrador = ruta_proyecto / CARPETA_BORRADORES / f"{slug}.md"
        if ruta_borrador.is_file():
            _actualizar_linea(
                ruta,
                estado,
                indice,
                _item_con_estado(
                    item, "procesado", procesado=hoy, borrador=rel_borrador
                ),
            )
            resultados.append(
                ResultadoItemCola(
                    item.entidad,
                    item.tipo,
                    "procesado",
                    rel_borrador,
                    aviso=f"Borrador existente no sobrescrito: {rel_borrador}",
                )
            )
            continue

        # 5. fase 2: borrador desde conocimiento general
        crudo_borrador: Optional[str] = None
        try:
            crudo_borrador = _llamar_llm(
                llm,
                prompt_borrador(entidad_resuelta, item.tipo, item.autor, item.contexto),
            )
            datos = _extraer_json(crudo_borrador, "borrador")
            resumen, ideas_clave, titulos, variantes = _validar_secciones(datos)
            borrador = PerfilDraft(
                entidad=entidad_resuelta,
                tipo=item.tipo,
                estado="pendiente_revision",
                generado=datetime.now(timezone.utc),
                origen="queue",
                obras=[ObraDraft(titulo=titulo, origen="ia") for titulo in titulos],
                variantes=variantes,
                autor=item.autor if item.tipo == "obra" else None,
                candidatos_propuestos=(
                    list(resolucion.candidatos) if len(resolucion.candidatos) > 1 else []
                ),
                contexto=item.contexto,
            )
            aviso = renderizar_aviso(framework, custom_notice, no_compliance)
            cuerpo = renderizar_cuerpo_borrador(
                resumen,
                ideas_clave,
                [obra.titulo for obra in borrador.obras],
                aviso,
            )
        except ErrorInfraestructuraLLM:
            raise
        except (ErrorContenidoCola, ValidationError, ValueError) as exc:
            _guardar_crudo_error(
                ruta_proyecto, entidad_resuelta, crudo_borrador or str(exc)
            )
            _actualizar_linea(
                ruta, estado, indice, _item_con_estado(item, "error", detalle=str(exc))
            )
            resultados.append(ResultadoItemCola(item.entidad, item.tipo, "error", str(exc)))
            continue

        ruta_borrador.parent.mkdir(parents=True, exist_ok=True)
        ruta_borrador.write_text(borrador.to_markdown(cuerpo), encoding="utf-8")
        _actualizar_linea(
            ruta,
            estado,
            indice,
            _item_con_estado(
                item, "procesado", procesado=hoy, borrador=rel_borrador
            ),
        )
        resultados.append(
            ResultadoItemCola(item.entidad, item.tipo, "procesado", rel_borrador)
        )
    return ResultadoProcesoCola(tuple(resultados))
