"""OpenCurator command-line interface.

Spec: openspec/changes/add-cli-layer/specs/cli-layer/spec.md

The CLI stays thin: it performs file I/O and console output, delegating all
conversion, metadata extraction and assembly to ``core.ingestion``.
"""

import functools
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List

import rich
import typer
from pydantic import ValidationError
from rich.panel import Panel
from rich.table import Table

from core.ingestion.assembler import (
    calcular_hash_archivo,
    ensamblar_documento,
    guardar_crudo,
)
from core.ingestion.converters import convertir_pdf, convertir_url
from core.ingestion.metadata import extraer_metadatos
from schemas.documento import DocumentoMetadata

from .config import CONFIG_FILENAME, crear_config, load_config
from .llm import crear_llm

INBOX = "00_inbox"
DOCS = "10_docs"
RAW = "raw"
META = "_meta"

app = typer.Typer(help="OpenCurator — curación de conocimiento asistida")
ingest_app = typer.Typer(help="Ingerir fuentes externas (PDF o URL)")
app.add_typer(ingest_app, name="ingest")


def _manejar_errores(func: Callable) -> Callable:
    """Render core exceptions as red messages and exit with code 2.

    Catches ``OSError`` (includes ``FileNotFoundError``), Pydantic
    ``ValidationError`` and ``ValueError`` so no Python traceback reaches the
    user.
    """

    @functools.wraps(func)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        try:
            return func(*args, **kwargs)
        except (OSError, ValidationError, ValueError) as exc:
            mensaje = " ".join(str(exc).split())
            rich.print(f"[red]Error:[/red] {mensaje}")
            raise typer.Exit(code=2) from None

    return wrapper


def _generacion(config: Dict[str, Any], ahora: datetime) -> Dict[str, Any]:
    llm_cfg = (config or {}).get("llm") or {}
    return {
        "proveedor": llm_cfg.get("provider"),
        "modelo": llm_cfg.get("model"),
        "fecha": ahora,
        "prompt_id": "metadata-extractor",
        "prompt_version": "1.0",
    }


def _escribir_documento(doc: DocumentoMetadata, cuerpo: str) -> Path:
    inbox = Path(INBOX)
    inbox.mkdir(parents=True, exist_ok=True)
    destino = inbox / f"{doc.id}.md"
    destino.write_text(doc.to_markdown(cuerpo), encoding="utf-8")
    return destino


def _mostrar_resumen(doc: DocumentoMetadata, destino: Path, hash_crudo: str) -> None:
    tabla = Table(show_header=False, box=None, padding=(0, 1))
    tabla.add_column(style="bold")
    tabla.add_column()
    tabla.add_row("ID", doc.id)
    tabla.add_row("Título", doc.titulo)
    tabla.add_row("Tipo", doc.tipo)
    tabla.add_row("Hash cuerpo", doc.hash_cuerpo or "-")
    tabla.add_row("Texto crudo", hash_crudo)
    tabla.add_row("Archivo", str(destino))
    rich.print(Panel(tabla, title="[green]✓ Documento ingerido[/green]", expand=False))


@app.command("init")
@_manejar_errores
def init(ruta: str = typer.Argument(".", help="Directorio del proyecto")) -> None:
    """Crea la estructura de carpetas y un config.yaml básico."""
    destino = Path(ruta)
    config = destino / CONFIG_FILENAME
    if config.exists():
        rich.print(
            f"[red]Error:[/red] Ya existe '{config}' en '{destino.resolve()}'. "
            "No se sobrescribe."
        )
        raise typer.Exit(code=2)

    destino.mkdir(parents=True, exist_ok=True)
    for carpeta in (INBOX, DOCS, RAW, META):
        (destino / carpeta).mkdir(parents=True, exist_ok=True)
    crear_config(ruta)

    rich.print(
        f"[green]✓[/green] Proyecto inicializado en [bold]{destino.resolve()}[/bold]"
    )
    for carpeta in (INBOX, DOCS, RAW, META):
        rich.print(f"  • {carpeta}/")
    rich.print(f"  • {CONFIG_FILENAME}")


@ingest_app.command("pdf")
@_manejar_errores
def ingest_pdf(ruta: str = typer.Argument(..., help="Ruta al archivo PDF")) -> None:
    """Convierte un PDF, extrae metadatos y guarda el documento en 00_inbox/."""
    cuerpo, crudo = convertir_pdf(ruta)
    hash_crudo = guardar_crudo(crudo, RAW)

    config = load_config()
    llm = crear_llm(config)
    metadatos = extraer_metadatos(crudo, "pdf", llm)

    ahora = datetime.now(timezone.utc)
    fuente = {
        "id": DocumentoMetadata.generar_id(Path(ruta).stem),
        "tipo": "pdf",
        "archivo_original": ruta,
        "hash_original": calcular_hash_archivo(ruta),
    }
    doc = ensamblar_documento(
        cuerpo,
        metadatos,
        fuente,
        procesamiento={"herramienta": "markitdown", "fecha_conversion": ahora},
        generacion=_generacion(config, ahora),
    )
    destino = _escribir_documento(doc, cuerpo)
    _mostrar_resumen(doc, destino, hash_crudo)


@ingest_app.command("url")
@_manejar_errores
def ingest_url(url: str = typer.Argument(..., help="URL a ingerir")) -> None:
    """Extrae una URL, extrae metadatos y guarda el documento en 00_inbox/."""
    cuerpo, crudo = convertir_url(url)
    hash_crudo = guardar_crudo(crudo, RAW)

    config = load_config()
    llm = crear_llm(config)
    metadatos = extraer_metadatos(crudo, "url", llm)

    ahora = datetime.now(timezone.utc)
    fuente = {
        "id": DocumentoMetadata.generar_id(url),
        "tipo": "url",
        "url": url,
        "fecha_consulta": date.today(),
    }
    doc = ensamblar_documento(
        cuerpo,
        metadatos,
        fuente,
        procesamiento={"herramienta": "trafilatura", "fecha_conversion": ahora},
        generacion=_generacion(config, ahora),
    )
    destino = _escribir_documento(doc, cuerpo)
    _mostrar_resumen(doc, destino, hash_crudo)


@app.command("validate")
@_manejar_errores
def validate() -> None:
    """Valida todos los documentos Markdown de 00_inbox/ y 10_docs/."""
    directorios = [Path(INBOX), Path(DOCS)]
    if not any(directorio.is_dir() for directorio in directorios):
        raise FileNotFoundError(
            "No se encontraron '00_inbox/' ni '10_docs/'. Ejecuta 'oc init' primero."
        )

    archivos: List[Path] = []
    for directorio in directorios:
        if directorio.is_dir():
            archivos.extend(sorted(directorio.glob("*.md")))

    tabla = Table(title="Validación de documentos")
    tabla.add_column("Archivo")
    tabla.add_column("Estado")
    tabla.add_column("Detalle")

    validos = 0
    con_errores = 0
    for archivo in archivos:
        try:
            DocumentoMetadata.desde_markdown(archivo.read_text(encoding="utf-8"))
        except (ValidationError, ValueError) as exc:
            con_errores += 1
            detalle = " ".join(str(exc).split())
            tabla.add_row(str(archivo), "[red]error[/red]", detalle)
        else:
            validos += 1
            tabla.add_row(str(archivo), "[green]válido[/green]", "")

    rich.print(tabla)
    rich.print(f"Válidos: [bold]{validos}[/bold] · Con errores: [bold]{con_errores}[/bold]")

    if con_errores:
        raise typer.Exit(code=1)


if __name__ == "__main__":
    app()
