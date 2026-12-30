"""Escaneo determinista de enlaces Markdown para poblar la cola.

Spec: openspec/changes/add-scan-command/specs/core-scan/spec.md

Extrae candidatos de wikilinks ``[[...]]`` y marcadores ``$...$`` sin LLM,
sin config.yaml y sin escribir nada. Las únicas escrituras las realiza la CLI
a través de ``core.queue.añadir_item``.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional, Sequence, Tuple

from core.queue import clave_entidad, clave_para_dedupe, leer_items
from schemas.documento import slugificar

# Directorios excluidos durante el recorrido recursivo (en cualquier nivel).
EXCLUIDAS: frozenset[str] = frozenset({"_meta", "_export", ".obsidian", "00_inbox", "raw"})

# Extensiones de archivo tratadas como enlaces a ficheros (no entidades).
EXTENSIONES_ARCHIVO: Tuple[str, ...] = (
    ".md",
    ".png",
    ".jpg",
    ".jpeg",
    ".gif",
    ".svg",
    ".webp",
    ".bmp",
    ".pdf",
    ".csv",
    ".json",
    ".yaml",
    ".yml",
    ".txt",
    ".canvas",
    ".excalidraw",
    ".mp4",
    ".mp3",
    ".html",
    ".zip",
)

_WIKILINK_RE = re.compile(r"\[\[([^\[\]\n]+)\]\]")
_DOLLAR_RE = re.compile(r"(?<!\$)\$([^$\n]+)\$(?!\$)")
_FENCE_ABRE_RE = re.compile(r"^([ \t]*)(`{3,}|~{3,})")


def _espacios(texto: str) -> str:
    """Reemplaza caracteres no-newline por espacios (preserva offsets)."""
    return "".join("\n" if caracter == "\n" else " " for caracter in texto)


def _enmascarar_codigo(texto: str) -> str:
    """Enmascara bloques cercados e inline code; preserva longitud y saltos."""
    lineas = texto.splitlines(keepends=True)
    salida: List[str] = []
    en_bloque = False
    caracter_cerca = ""
    longitud_cerca = 0

    for linea in lineas:
        coincide = _FENCE_ABRE_RE.match(linea)
        if not en_bloque:
            if coincide:
                en_bloque = True
                cerca = coincide.group(2)
                caracter_cerca = cerca[0]
                longitud_cerca = len(cerca)
                salida.append(_espacios(linea))
            else:
                salida.append(linea)
        else:
            salida.append(_espacios(linea))
            if coincide:
                cerca = coincide.group(2)
                if cerca[0] == caracter_cerca and len(cerca) >= longitud_cerca:
                    # línea de cierre: solo si el resto es whitespace
                    resto = linea[coincide.end() :].strip()
                    if resto == "":
                        en_bloque = False

    enmascarado = "".join(salida)
    # Inline code: `...` o ``...`` (sin saltos de línea, sin backtick interno).
    enmascarado = re.sub(
        r"(?<!`)`[^`\n]+`(?!`)", lambda m: " " * len(m.group(0)), enmascarado
    )
    enmascarado = re.sub(
        r"(?<!`)``[^`\n]+``(?!`)", lambda m: " " * len(m.group(0)), enmascarado
    )
    return enmascarado


def _limpiar_wikilink(destino: str) -> Optional[str]:
    objetivo = destino.split("|", 1)[0]
    objetivo = objetivo.split("#", 1)[0].strip()
    if not objetivo:
        return None
    if objetivo.startswith("^"):
        return None
    if "/" in objetivo:
        return None
    minuscula = objetivo.lower()
    if any(minuscula.endswith(ext) for ext in EXTENSIONES_ARCHIVO):
        return None
    return objetivo


def _limpiar_dolar(contenido: str) -> Optional[str]:
    contenido = contenido.strip()
    if len(contenido) < 2:
        return None
    if any(caracter in contenido for caracter in "\\=^_{}") or any(
        caracter.isdigit() for caracter in contenido
    ):
        return None
    return contenido


def extraer_enlaces(texto: str) -> List[str]:
    """Extrae menciones de entidad de wikilinks y marcadores ``$...$``.

    Devuelve candidatos en orden de aparición (incluye repeticiones). No llama
    al LLM y no escribe nada. Aplica las reglas de descarte del spec antes de
    devolver; los candidatos devueltos aún pueden fallar ``validar_entidad``.
    """
    masked = _enmascarar_codigo(texto)
    hallazgos: List[Tuple[int, int, str]] = []
    ocupados: List[Tuple[int, int]] = []

    for match in _WIKILINK_RE.finditer(masked):
        nombre = _limpiar_wikilink(match.group(1))
        if nombre is None:
            continue
        hallazgos.append((match.start(), match.end(), nombre))
        ocupados.append((match.start(), match.end()))

    for match in _DOLLAR_RE.finditer(masked):
        if any(not (match.end() <= inicio or match.start() >= fin) for inicio, fin in ocupados):
            continue
        nombre = _limpiar_dolar(match.group(1))
        if nombre is None:
            continue
        hallazgos.append((match.start(), match.end(), nombre))

    hallazgos.sort(key=lambda item: (item[0], item[1]))
    return [nombre for _, _, nombre in hallazgos]


def seleccionar_archivos(ruta: Path) -> List[Path]:
    """Devuelve los archivos Markdown a escanear, ordenados y filtrados.

    Si ``ruta`` es un archivo, debe ser ``.md``. Si es un directorio, se
    recorre recursivamente podando ``EXCLUIDAS`` en cualquier nivel.
    """
    ruta = Path(ruta)
    if not ruta.exists():
        raise FileNotFoundError(f"No existe la ruta: {ruta}")
    if ruta.is_file():
        if ruta.suffix.lower() != ".md":
            raise ValueError(f"El archivo no es Markdown: {ruta}")
        return [ruta]
    if not ruta.is_dir():
        raise ValueError(f"La ruta no es un archivo ni directorio: {ruta}")

    seleccionados: List[Path] = []
    # Recorrido determinista: ordenar directorios y ficheros en cada nivel.
    pendientes = [ruta]
    while pendientes:
        actual = pendientes.pop(0)
        try:
            entradas = sorted(actual.iterdir(), key=lambda p: p.name)
        except OSError:
            # Se reportará al leer; aquí solo no podemos listar.
            continue
        directorios: List[Path] = []
        for entrada in entradas:
            if entrada.is_dir():
                if entrada.name not in EXCLUIDAS:
                    directorios.append(entrada)
            elif entrada.is_file() and entrada.suffix.lower() == ".md":
                seleccionados.append(entrada)
        # DFS ordenado por nombre: insertar en orden inverso al frente.
        for directorio in reversed(directorios):
            pendientes.insert(0, directorio)
    return seleccionados


@dataclass(frozen=True)
class ResultadoEscaneo:
    """Resultado determinista de un escaneo.

    Invariante: ``unicas == curadas + en_cola + nuevas``.
    """

    enlaces: int
    unicas: int
    curadas: int
    en_cola: int
    nuevas: Tuple[str, ...]
    avisos: Tuple[str, ...] = ()
    archivos_leidos: int = 0
    archivos_fallidos: int = 0


def _clave_perfil(tipo: str, entidad: str) -> Optional[object]:
    """Clave comparable para detección de perfiles ya existentes en memoria."""
    from core.names import normalizar_autor

    if tipo == "autor":
        clave = normalizar_autor(entidad)
        return ("autor", clave) if clave else None
    slug = slugificar(entidad)
    return ("slug", slug) if slug else None


def _cargar_claves_perfiles(ruta_proyecto: Path) -> Tuple[set, set]:
    """Carga claves de perfiles existentes (slugs y autores normalizados)."""
    from core.generation.profile_merger import _leer_perfil, _nombres
    import yaml

    perfiles = ruta_proyecto / "_meta" / "perfiles"
    slugs: set[str] = set()
    autores: set[str] = set()
    if not perfiles.is_dir():
        return slugs, autores
    for ruta in sorted(perfiles.glob("*.md"), key=lambda r: r.name):
        slugs.add(ruta.stem)
        try:
            perfil = _leer_perfil(ruta)
        except (OSError, ValueError, yaml.YAMLError):
            continue
        # slug del nombre de entidad por si el fichero se llama distinto
        slug_entidad = slugificar(perfil.entidad)
        if slug_entidad:
            slugs.add(slug_entidad)
        autores.update(_nombres(perfil))
    return slugs, autores


def _perfil_existe_memo(
    tipo: str, entidad: str, slugs: set[str], autores: set[str]
) -> bool:
    from core.names import normalizar_autor

    slug = slugificar(entidad)
    if slug and slug in slugs:
        return True
    if tipo == "autor":
        clave = normalizar_autor(entidad)
        return bool(clave) and clave in autores
    return bool(slug) and slug in slugs


def planificar_escaneo(
    ruta_proyecto: Path,
    archivos: Sequence[Path],
    *,
    tipo: str = "autor",
) -> ResultadoEscaneo:
    """Planifica el escaneo sin escribir nada.

    Lee los archivos, extrae candidatos, deduplica (primera aparición) y
    clasifica contra perfiles existentes y la cola (cualquier estado).
    """
    from core.queue import TIPOS_COLA
    from core.queue import validar_entidad

    if tipo not in TIPOS_COLA:
        raise ValueError(
            f"Tipo inválido '{tipo}'; valores permitidos: {', '.join(TIPOS_COLA)}"
        )

    # Cola: una sola lectura; clave (tipo, clave_normalizada) en CUALQUIER estado.
    items = leer_items(ruta_proyecto)
    claves_cola = {clave_para_dedupe(item) for item in items}

    # Perfiles: una sola carga.
    slugs_perfiles, autores_perfiles = _cargar_claves_perfiles(ruta_proyecto)

    enlaces = 0
    avisos: List[str] = []
    vistos: set[Tuple[str, str]] = set()
    nuevos: List[str] = []
    curadas = 0
    en_cola = 0
    leidos = 0
    fallidos = 0

    for ruta in archivos:
        try:
            texto = ruta.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            avisos.append(f"{ruta.name}: {exc}")
            fallidos += 1
            continue
        leidos += 1
        for nombre in extraer_enlaces(texto):
            try:
                nombre_limpio = validar_entidad(nombre)
            except ValueError as exc:
                # Aviso por entidad inválida única (dedupe por texto crudo).
                avisos.append(f"Entidad no válida '{nombre}': {exc}")
                continue
            enlaces += 1
            clave = (tipo, clave_entidad(tipo, nombre_limpio))
            if clave in vistos:
                continue
            vistos.add(clave)
            if _perfil_existe_memo(tipo, nombre_limpio, slugs_perfiles, autores_perfiles):
                curadas += 1
                continue
            if clave in claves_cola:
                en_cola += 1
                continue
            nuevos.append(nombre_limpio)

    unicas = curadas + en_cola + len(nuevos)
    return ResultadoEscaneo(
        enlaces=enlaces,
        unicas=unicas,
        curadas=curadas,
        en_cola=en_cola,
        nuevas=tuple(nuevos),
        avisos=tuple(avisos),
        archivos_leidos=leidos,
        archivos_fallidos=fallidos,
    )
