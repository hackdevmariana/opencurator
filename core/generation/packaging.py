"""Empaquetado y desempaquetado de perfiles de autor para wikis federadas.

Empaqueta la capa "universal" de un perfil (entidad, variantes, resumen,
obras) y opcionalmente vacía la capa "local" (referencias). La importación
fusiona sin sobrescribir: solo variantes y obras, preservando el cuerpo local.

Spec: openspec/changes/2026-12-14-add-profile-packaging/specs/core-generation/spec.md
"""

from __future__ import annotations

import json
import re
import tarfile
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

import yaml

from core.generation.profile import mergear_variantes
from core.generation.profile_merger import _leer_perfil, _partir
from schemas.documento import slugificar

FORMATO = "opencurator-perfiles"
VERSION = 1
MANIFEST = "manifest.json"
PLACEHOLDER_REFERENCIAS = (
    "_(Las referencias se generarán al ejecutar oc enrich-profiles en esta wiki)_"
)
_ENCABEZADO_REFERENCIAS = re.compile(r"(?m)^## Referencias[ \t]*$")
_SIGUIENTE_SECCION = re.compile(r"(?m)^## ")


@dataclass(frozen=True)
class PaqueteExportado:
    """Resultado de empaquetar perfiles."""

    ruta: Path
    perfiles: int
    strip_refs: bool


@dataclass(frozen=True)
class ResultadoImportacion:
    """Resultado de importar un paquete de perfiles."""

    nuevos: Tuple[str, ...]
    fusionados: Tuple[str, ...]
    sin_cambios: Tuple[str, ...]


def sin_referencias(texto: str) -> str:
    """Devuelve ``texto`` con ``## Referencias`` vaciada al placeholder.

    Preserva la cabecera de la sección y el resto del cuerpo byte a byte.
    Si el perfil no tiene frontmatter o no tiene sección de referencias, se
    devuelve sin cambios.
    """
    partes = texto.split("---", 2)
    if len(partes) < 3:
        return texto
    cuerpo = partes[2]
    encabezado = _ENCABEZADO_REFERENCIAS.search(cuerpo)
    if encabezado is None:
        return texto
    fin_encabezado = cuerpo.find("\n", encabezado.end())
    if fin_encabezado == -1:
        nuevo_cuerpo = (
            cuerpo[: encabezado.start()]
            + "## Referencias\n\n"
            + PLACEHOLDER_REFERENCIAS
            + "\n"
        )
    else:
        resto = cuerpo[fin_encabezado + 1 :]
        siguiente = _SIGUIENTE_SECCION.search(resto)
        cola = resto[siguiente.start() :] if siguiente else ""
        nuevo_cuerpo = (
            cuerpo[: fin_encabezado + 1]
            + "\n"
            + PLACEHOLDER_REFERENCIAS
            + "\n"
        )
        if cola:
            if not nuevo_cuerpo.endswith("\n\n"):
                nuevo_cuerpo += "\n"
            nuevo_cuerpo += cola
    return f"{partes[0]}---{partes[1]}---{nuevo_cuerpo}"


def _nombre_seguro(nombre: str) -> str:
    """Valida un nombre de entrada de tar (solo nombre de fichero plano)."""
    if not nombre or nombre != Path(nombre).name:
        raise ValueError(f"Entrada de paquete no segura: {nombre!r}")
    if nombre in {".", ".."} or "/" in nombre or "\\" in nombre:
        raise ValueError(f"Entrada de paquete no segura: {nombre!r}")
    return nombre


def _manifest(entradas: List[Dict[str, str]], ahora: datetime) -> Dict[str, object]:
    return {
        "formato": FORMATO,
        "version": VERSION,
        "fecha_creacion": ahora.isoformat(),
        "perfiles": entradas,
    }


def empaquetar_perfiles(
    rutas: Sequence[Path],
    output: Path,
    strip_refs: bool,
    ahora: Optional[datetime] = None,
) -> PaqueteExportado:
    """Empaqueta perfiles en ``output`` como ``.tar.gz``.

    ``rutas`` debe contener al menos un perfil. Cada ruta se lee y valida como
    perfil (debe declarar ``entidad``). Devuelve un :class:`PaqueteExportado`.
    """
    if not rutas:
        raise ValueError("No hay perfiles para empaquetar.")
    momento = ahora or datetime.now(timezone.utc)
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)

    entradas: List[Dict[str, str]] = []
    miembros: List[tuple[str, bytes]] = []
    vistos: set[str] = set()
    for ruta in rutas:
        ruta = Path(ruta)
        perfil = _leer_perfil(ruta)
        nombre = _nombre_seguro(ruta.name)
        if nombre in vistos:
            raise ValueError(f"Perfil duplicado en el paquete: {nombre!r}")
        vistos.add(nombre)
        texto = ruta.read_text(encoding="utf-8")
        if strip_refs:
            texto = sin_referencias(texto)
        miembros.append((nombre, texto.encode("utf-8")))
        entradas.append({"archivo": nombre, "entidad": perfil.entidad})

    manifiesto = json.dumps(
        _manifest(entradas, momento), ensure_ascii=False, indent=2
    ).encode("utf-8")

    with tarfile.open(output, "w:gz") as tar:
        info = tarfile.TarInfo(MANIFEST)
        info.size = len(manifiesto)
        info.mtime = int(momento.timestamp())
        from io import BytesIO

        tar.addfile(info, BytesIO(manifiesto))
        for nombre, contenido in miembros:
            info = tarfile.TarInfo(nombre)
            info.size = len(contenido)
            info.mtime = int(momento.timestamp())
            tar.addfile(info, BytesIO(contenido))

    return PaqueteExportado(ruta=output, perfiles=len(miembros), strip_refs=strip_refs)


def _validar_miembro(miembro: tarfile.TarInfo) -> str:
    nombre = miembro.name
    if miembro.issym() or miembro.islnk():
        raise ValueError(f"Entrada de paquete no permitida (enlace): {nombre!r}")
    if miembro.isdir():
        raise ValueError(f"Entrada de paquete no permitida (directorio): {nombre!r}")
    if not miembro.isfile():
        raise ValueError(f"Entrada de paquete no permitida: {nombre!r}")
    if nombre.startswith("/") or "\\" in nombre:
        raise ValueError(f"Entrada de paquete no segura: {nombre!r}")
    partes = Path(nombre).parts
    if len(partes) != 1 or partes[0] in {".", ".."}:
        raise ValueError(f"Entrada de paquete no segura: {nombre!r}")
    if nombre != MANIFEST and not nombre.endswith(".md"):
        raise ValueError(f"Entrada de paquete no permitida: {nombre!r}")
    return nombre


def _leer_miembro(tar: tarfile.TarFile, miembro: tarfile.TarInfo) -> bytes:
    extraido = tar.extractfile(miembro)
    if extraido is None:
        raise ValueError(f"No se pudo leer la entrada: {miembro.name!r}")
    with extraido:
        return extraido.read()


def _obras_frontmatter(crudas: object) -> List[Dict[str, str]]:
    if crudas is None:
        return []
    if not isinstance(crudas, list):
        raise ValueError("'obras' debe ser una lista")
    obras: List[Dict[str, str]] = []
    for obra in crudas:
        if isinstance(obra, dict):
            titulo = str(obra.get("titulo") or "").strip()
            origen = str(obra.get("origen") or "ia")
        elif isinstance(obra, str):
            titulo, origen = obra.strip(), "ia"
        else:
            continue
        if titulo:
            obras.append({"titulo": titulo, "origen": origen})
    return obras


def _fusionar_contenido(local_texto: str, entrante_texto: str) -> str:
    """Fusiona variantes y obras del entrante en el local.

    Conserva el cuerpo local (incluidas referencias) byte a byte. Las
    variantes/obras locales ganan.
    """
    datos_local, cuerpo_local = _partir(local_texto)
    datos_entrante, _ = _partir(entrante_texto)

    variantes_locales = datos_local.get("variantes") or []
    variantes_entrantes = datos_entrante.get("variantes") or []
    if not isinstance(variantes_locales, list):
        raise ValueError("'variantes' debe ser una lista")
    if not isinstance(variantes_entrantes, list):
        variantes_entrantes = []
    variantes = mergear_variantes(
        [v for v in variantes_locales if isinstance(v, str)],
        [v for v in variantes_entrantes if isinstance(v, str)],
    )

    obras_locales = _obras_frontmatter(datos_local.get("obras"))
    obras_entrantes = _obras_frontmatter(datos_entrante.get("obras"))
    obras: List[Dict[str, str]] = [dict(obra) for obra in obras_locales]
    claves = {slugificar(obra["titulo"]) for obra in obras}
    for obra in obras_entrantes:
        clave = slugificar(obra["titulo"])
        if clave and clave not in claves:
            claves.add(clave)
            obras.append(dict(obra))

    datos: Dict[str, object] = dict(datos_local)
    datos["obras"] = obras
    if variantes:
        datos["variantes"] = variantes
    else:
        datos.pop("variantes", None)

    frontmatter = yaml.safe_dump(datos, sort_keys=False, allow_unicode=True)
    cuerpo = cuerpo_local
    return f"---\n{frontmatter}---\n\n{cuerpo}".rstrip("\n") + "\n"


def desempaquetar_perfiles(
    archivo: Path,
    destino: Path,
) -> ResultadoImportacion:
    """Importa un paquete de perfiles en ``destino``.

    Valida todo antes de escribir nada. Devuelve un :class:`ResultadoImportacion`.
    """
    archivo = Path(archivo)
    destino = Path(destino)
    if not archivo.is_file():
        raise ValueError(f"No se encontró el paquete: {archivo}")

    with tarfile.open(archivo, "r:gz") as tar:
        miembros = tar.getmembers()
        nombres: List[str] = []
        vistos: set[str] = set()
        for miembro in miembros:
            nombre = _validar_miembro(miembro)
            if nombre in vistos:
                raise ValueError(f"Entrada duplicada en el paquete: {nombre!r}")
            vistos.add(nombre)
            nombres.append(nombre)

        if MANIFEST not in vistos:
            raise ValueError("El paquete no contiene manifest.json.")

        manifiesto = json.loads(_leer_miembro(tar, tar.getmember(MANIFEST)).decode("utf-8"))
        if not isinstance(manifiesto, dict):
            raise ValueError("manifest.json no es un objeto JSON.")
        if manifiesto.get("formato") != FORMATO:
            raise ValueError("El paquete no es un paquete de perfiles de OpenCurator.")
        perfiles_decl = manifiesto.get("perfiles")
        if not isinstance(perfiles_decl, list):
            raise ValueError("manifest.json no declara la lista 'perfiles'.")

        declarados: List[str] = []
        vistos_decl: set[str] = set()
        for entrada in perfiles_decl:
            if not isinstance(entrada, dict):
                raise ValueError("Entrada de manifest inválida.")
            nombre = entrada.get("archivo")
            if not isinstance(nombre, str) or not nombre:
                raise ValueError("Entrada de manifest sin 'archivo'.")
            nombre = _nombre_seguro(nombre)
            if not nombre.endswith(".md"):
                raise ValueError(f"Entrada de manifest no permitida: {nombre!r}")
            if nombre in vistos_decl:
                raise ValueError(f"Perfil duplicado en manifest: {nombre!r}")
            vistos_decl.add(nombre)
            declarados.append(nombre)

        md_nombres = sorted(n for n in nombres if n.endswith(".md"))
        if sorted(declarados) != md_nombres:
            raise ValueError("manifest.json no coincide con los perfiles del paquete.")

        # parsear y preparar todo antes de escribir
        acciones: List[tuple[str, str, str]] = []  # (nombre, contenido, modo)
        for nombre in declarados:
            contenido = _leer_miembro(tar, tar.getmember(nombre)).decode("utf-8")
            # valida que es perfil con entidad
            _leer_perfil_texto(contenido, nombre)
            ruta_destino = destino / nombre
            if ruta_destino.exists():
                local = ruta_destino.read_text(encoding="utf-8")
                if contenido == local:
                    acciones.append((nombre, local, "igual"))
                else:
                    fusionado = _fusionar_contenido(local, contenido)
                    if fusionado == local:
                        acciones.append((nombre, local, "igual"))
                    else:
                        acciones.append((nombre, fusionado, "fusion"))
            else:
                acciones.append((nombre, contenido, "nuevo"))

    destino.mkdir(parents=True, exist_ok=True)
    nuevos: List[str] = []
    fusionados: List[str] = []
    sin_cambios: List[str] = []
    for nombre, contenido, modo in acciones:
        ruta_destino = destino / nombre
        if modo == "nuevo":
            ruta_destino.write_text(contenido, encoding="utf-8")
            nuevos.append(nombre)
        elif modo == "fusion":
            ruta_destino.write_text(contenido, encoding="utf-8")
            fusionados.append(nombre)
        else:
            sin_cambios.append(nombre)

    return ResultadoImportacion(
        nuevos=tuple(nuevos),
        fusionados=tuple(fusionados),
        sin_cambios=tuple(sin_cambios),
    )


def _leer_perfil_texto(texto: str, nombre: str):
    """Valida que ``texto`` es un perfil con ``entidad``."""
    datos, _ = _partir(texto)
    entidad = datos.get("entidad")
    if not isinstance(entidad, str) or not entidad.strip():
        raise ValueError(f"el perfil '{nombre}' no declara 'entidad'")
    return datos
