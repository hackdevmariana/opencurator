"""Cleaning of artificial line breaks and page numbering in Markdown bodies.

Only the body of a document is cleaned; the frontmatter is the caller's
responsibility (see ``oc normalize``). Rules never touch fenced code blocks.
"""

import re
from pathlib import Path

from schemas.documento import DocumentoMetadata

_VALLA = "```"
_BLANCO = r"[ \t\xa0]"
_INICIO_BLOQUE = re.compile(r"^(?:#|[-*+>|`]|\d+[.)]\s)")
_INICIO_MAYUSCULA = re.compile(rf"^{_BLANCO}*[A-ZÁÉÍÓÚÑ\d]")
_LINEA_NUMEROS = re.compile(
    rf"^{_BLANCO}*\d+(?:{_BLANCO}+\d+)*{_BLANCO}*$"
)


def _aplicar_fuera_de_codigo(texto: str, funcion) -> str:
    """Apply ``funcion`` to the chunks outside fenced code blocks."""
    salida = []
    buffer = []
    en_codigo = False
    for linea in texto.splitlines(keepends=True):
        if linea.lstrip().startswith(_VALLA):
            if buffer:
                salida.append(funcion("".join(buffer)))
                buffer = []
            salida.append(linea)
            en_codigo = not en_codigo
            continue
        if en_codigo:
            salida.append(linea)
        else:
            buffer.append(linea)
    if buffer:
        salida.append(funcion("".join(buffer)))
    return "".join(salida)


def _colapsar_espacios(texto: str) -> str:
    texto = re.sub(rf"(?m)^{_BLANCO}+$", "", texto)
    texto = re.sub(rf"{_BLANCO}{{2,}}", " ", texto)
    return re.sub(r"\n{3,}", "\n\n", texto)


def _quitar_paginacion_tramo(tramo: str) -> str:
    tramo = re.sub(
        rf"(?m)^{_BLANCO}*\d+(?:{_BLANCO}+\d+)*{_BLANCO}*\n?", "", tramo
    )
    return _colapsar_espacios(tramo)


def _unir_tramo(tramo: str) -> str:
    # Guión seguido de mayúscula: apellido compuesto, se conserva el guión.
    tramo = re.sub(r"-\n([A-ZÁÉÍÓÚÑ])", r"-\1", tramo)
    # Guión seguido de minúscula: separación silábica, se elimina el guión.
    tramo = re.sub(r"-\n([a-záéíóúñ])", r"\1", tramo)

    tramo = re.sub(rf"(?m)^{_BLANCO}+$", "", tramo)

    salida = []
    for linea in tramo.split("\n"):
        anterior = salida[-1] if salida else ""
        if not anterior or not linea.strip():
            salida.append(linea)
            continue
        if _INICIO_BLOQUE.match(linea.lstrip()):
            salida.append(linea)
            continue
        if _INICIO_MAYUSCULA.match(linea):
            salida.append(linea)
            continue
        if _LINEA_NUMEROS.match(anterior) or _LINEA_NUMEROS.match(linea):
            salida.append(linea)
            continue
        prefijo = anterior.rstrip()
        if (
            _INICIO_BLOQUE.match(anterior.lstrip())
            or prefijo.endswith((".", "!", "?"))
            or prefijo.endswith("\\")
        ):
            salida.append(linea)
            continue
        salida[-1] = anterior + " " + linea

    return _colapsar_espacios("\n".join(salida))


def _eliminar_paginacion(texto: str) -> str:
    """Remove lines that only contain a page number, outside code blocks."""
    return _aplicar_fuera_de_codigo(texto, _quitar_paginacion_tramo).strip()


def _unir_lineas(texto: str) -> str:
    """Join hyphenated words and artificial line breaks, outside code."""
    return _aplicar_fuera_de_codigo(texto, _unir_tramo).strip()


def limpiar_contenido(texto: str) -> str:
    """Remove page numbers and artificial line breaks from a Markdown body."""
    return _unir_lineas(_eliminar_paginacion(texto))


def actualizar_hash_cuerpo(ruta_md: Path) -> bool:
    """Rewrite the frontmatter ``hash_cuerpo`` with the SHA-256 of the body.

    Returns ``False`` when the file has no valid frontmatter or no
    ``hash_cuerpo`` field, leaving it untouched.
    """
    contenido = ruta_md.read_text(encoding="utf-8")
    partes = contenido.split("---", 2)
    if len(partes) < 3:
        return False

    nuevo_hash = DocumentoMetadata.calcular_hash(partes[2])
    frontmatter, reemplazos = re.subn(
        r"(?m)^(hash_cuerpo:\s*)sha256:[a-f0-9]+",
        lambda coincidencia: coincidencia.group(1) + nuevo_hash,
        partes[1],
        count=1,
    )
    if not reemplazos:
        return False

    ruta_md.write_text(
        partes[0] + "---" + frontmatter + "---" + partes[2],
        encoding="utf-8",
    )
    return True
