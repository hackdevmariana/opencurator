"""OpenCurator command-line interface.

Spec: openspec/changes/add-cli-layer/specs/cli-layer/spec.md
Spec: openspec/changes/add-note-command/specs/cli-layer/spec.md
Spec: openspec/changes/add-review-works/specs/cli-layer/spec.md
Spec: openspec/changes/add-split-from-index/specs/cli-layer/spec.md
Spec: openspec/changes/add-link-command/specs/cli-layer/spec.md
Spec: openspec/changes/add-analyze-relations/specs/cli-layer/spec.md
Spec: openspec/changes/2026-12-09-add-review-relations/specs/cli-layer/spec.md
Spec: openspec/changes/2026-12-09-add-export-obsidian/specs/cli-layer/spec.md
Spec: openspec/changes/2026-12-09-add-remove-command/specs/cli-layer/spec.md
Spec: openspec/changes/2026-12-10-add-vigencia-tracing/specs/cli-layer/spec.md
Spec: openspec/changes/2026-12-11-add-unpack-command/specs/cli-layer/spec.md

The CLI stays thin: it performs file I/O and console output, delegating all
conversion, metadata extraction and assembly to ``core.ingestion``.
"""

import csv
import difflib
import functools
import json
import re
import shutil
import subprocess
import sys
import tarfile
import zipfile
from dataclasses import asdict
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

import rich
import typer
import yaml
from pydantic import ValidationError
from rich.console import Group
from rich.markup import escape
from rich.panel import Panel
from rich.prompt import Confirm, Prompt
from rich.progress import (
    BarColumn,
    MofNCompleteColumn,
    Progress,
    SpinnerColumn,
    TextColumn,
)
from rich.table import Table
import warnings
from urllib3.exceptions import DependencyWarning

warnings.filterwarnings("ignore", category=DependencyWarning)

from core.ingestion.assembler import (
    calcular_hash_archivo,
    ensamblar_documento,
    guardar_crudo,
)
from core.ingestion.converters import convertir_pdf, convertir_url
from core.ingestion.metadata import extraer_metadatos
from core.ingestion.naming import sugerir_id_desde_nombre
from core.generation.glossary import (
    PLACEHOLDER,
    agrupar_conceptos,
    generar_definiciones,
    parsear_glosario,
    renderizar_markdown,
)
from core.cleaning import (
    _eliminar_paginacion,
    _unir_lineas,
    actualizar_hash_cuerpo,
    limpiar_contenido,
)
from core.names import normalizar_autor
from core.query import (
    AUTOR_DESCONOCIDO,
    Estadisticas,
    ObraResumen,
    actualizar_vigencia,
    añadir_nota,
    añadir_relacion,
    buscar_documentos,
    ParCandidato,
    detectar_candidatos,
    documentos_vencidos,
    eliminar_documento,
    estadisticas,
    leer_metadatos,
    listar_obras_por_autor,
    referencias_entrantes,
    rutas_documentos,
    vigencia_caducada,
)
from core.generation.profile import (
    SECCIONES,
    Secciones,
    buscar_menciones,
    construir_contexto as construir_contexto_perfil,
    extraer_obras_de_metadatos,
    generar_secciones,
    generar_variantes_automaticas,
    mergear_variantes,
    renderizar_markdown as renderizar_perfil,
)
from core.generation.quotes import (
    extraer_citas_libro,
    extraer_citas_tema,
    renderizar_citas,
)
from core.generation.relations import analizar_relaciones
from core.generation.criterion import crear_criterio
from core.export.obsidian import exportar_obsidian
from schemas.documento import NIVELES_CRITERIO, DocumentoMetadata, slugificar

from .config import (
    CONFIG_FILENAME,
    AppConfig,
    LLMConfig,
    ProviderConfig,
    crear_config,
    load_config,
)
from .llm import crear_llm
from .rename import CARACTERES_PELIGROSOS, planificar, seleccionar_archivos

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
            mensaje = str(exc)
            rich.print(f"[red]Error:[/red] {mensaje}")
            raise typer.Exit(code=2) from None

    return wrapper


def _generacion(config: AppConfig, ahora: datetime) -> Dict[str, Any]:
    proveedor = config.llm.default_provider
    cfg = config.llm.providers[proveedor]
    return {
        "proveedor": proveedor,
        "modelo": cfg.model,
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
    rich.print(
        "[dim]Siguiente paso: ejecuta [bold]oc setup[/bold] para ajustar el LLM.[/dim]"
    )


def _extraer_zip(archivo: Path, destino: Path) -> None:
    """Extract ``archivo`` into ``destino`` without overwriting files.

    Members are written one by one: directory entries are created with
    ``mkdir(parents=True, exist_ok=True)`` and members whose target already
    exists are skipped. Any member whose resolved path escapes ``destino``
    (zip-slip) aborts with ``ValueError``.

Spec: openspec/changes/2026-12-11-add-unpack-command/specs/cli-layer/spec.md
Spec: openspec/changes/2026-12-12-add-rename-pdfs/specs/cli-layer/spec.md

    """
    destino_resuelto = destino.resolve()
    try:
        with zipfile.ZipFile(archivo) as comprimido:
            for miembro in comprimido.infolist():
                objetivo = (destino / miembro.filename).resolve()
                if not objetivo.is_relative_to(destino_resuelto):
                    raise ValueError(
                        f"Entrada insegura en '{archivo.name}': "
                        f"'{miembro.filename}'"
                    )
                if miembro.is_dir():
                    objetivo.mkdir(parents=True, exist_ok=True)
                    continue
                if objetivo.exists():
                    continue
                objetivo.parent.mkdir(parents=True, exist_ok=True)
                with comprimido.open(miembro) as origen, objetivo.open(
                    "wb"
                ) as salida:
                    shutil.copyfileobj(origen, salida)
    except (zipfile.BadZipFile, RuntimeError) as exc:
        raise ValueError(
            f"No se pudo descomprimir '{archivo.name}': {exc}"
        ) from None


@app.command("unpack")
@_manejar_errores
def unpack(
    directorio: str = typer.Argument(".", help="Directorio con archivos ZIP"),
) -> None:
    """Descomprime todos los *.zip del directorio en el mismo sitio."""
    base = Path(directorio)
    if not base.is_dir():
        raise ValueError(f"No existe el directorio '{directorio}'")

    zips = sorted(
        ruta
        for ruta in base.iterdir()
        if ruta.is_file() and ruta.suffix.lower() == ".zip"
    )
    if not zips:
        rich.print("[yellow]No se encontraron archivos ZIP[/yellow]")
        return

    for archivo in zips:
        _extraer_zip(archivo, base)

    rich.print(
        f"[green]✓[/green] {len(zips)} archivos ZIP descomprimidos "
        f"en {escape(directorio)}"
    )


@app.command("rename-pdfs")
@_manejar_errores
def rename_pdfs(
    directorio: str = typer.Argument(".", help="Directorio con archivos PDF"),
    apply: bool = typer.Option(
        False, "--apply", help="Ejecutar los renombrados (dry-run por defecto)"
    ),
    model: Optional[str] = typer.Option(
        None, "--model", help="Modelo de Ollama (sobrescribe config.yaml)"
    ),
) -> None:
    """Renombra PDFs a Autor__Titulo.pdf usando el LLM local.

    Por defecto solo muestra la tabla propuesta; --apply ejecuta los
    renombrados sin sobrescribir destinos existentes. Distinto de
    `oc rename`, que normaliza nombres sin leer el contenido.
    """
    from core.extraction.author_normalizer import (
        normalizar_autor_desde_perfiles,
    )
    from core.extraction.pdf_metadata import (
        ErrorExtraccion,
        construir_nombre_pdf,
        extraer_metadatos_pdf,
    )

    base = Path(directorio)
    if not base.is_dir():
        raise ValueError(f"No existe el directorio '{directorio}'")

    pdfs = sorted(
        ruta
        for ruta in base.iterdir()
        if ruta.is_file() and ruta.suffix.lower() == ".pdf"
    )
    if not pdfs:
        rich.print("[yellow]No se encontraron archivos PDF[/yellow]")
        return

    config = load_config()
    if model is not None:
        config.llm.providers[config.llm.default_provider].model = model
    llm = crear_llm(config)

    perfiles_dir = Path.cwd() / "_meta" / "perfiles"
    filas: List[tuple[str, str, str, bool]] = []
    no_normalizados = 0
    for ruta in pdfs:
        try:
            extraccion = extraer_metadatos_pdf(ruta, llm)
        except ErrorExtraccion as exc:
            estado = (
                "⚠️ Sin texto"
                if exc.motivo == "sin_texto"
                else "⚠️ Revisar manualmente"
            )
            filas.append((ruta.name, "-", estado, False))
            continue

        canonico = normalizar_autor_desde_perfiles(extraccion.autor, perfiles_dir)
        if canonico is None:
            no_normalizados += 1
            filas.append((ruta.name, "-", "⚠️ Autor no normalizado", False))
            continue

        propuesto = construir_nombre_pdf(canonico, extraccion.titulo)
        destino = ruta.with_name(propuesto)
        if propuesto == ruta.name:
            filas.append((ruta.name, propuesto, "✓ Sin cambios", False))
        elif destino.exists():
            filas.append((ruta.name, propuesto, "⚠️ Destino existe", True))
        elif apply:
            ruta.rename(destino)
            filas.append((ruta.name, propuesto, "✓ Renombrado", False))
        else:
            filas.append((ruta.name, propuesto, "⏳ Pendiente", False))

    tabla = Table(title="Renombrar PDFs")
    tabla.add_column("Original", style="yellow")
    tabla.add_column("Propuesto", style="green")
    tabla.add_column("Estado")
    for original, propuesto, estado, rojo in filas:
        estado_celda = f"[red]{estado}[/red]" if rojo else estado
        tabla.add_row(escape(original), escape(propuesto), estado_celda)
    rich.print(tabla)
    if no_normalizados:
        rich.print(
            f"\n[yellow]⚠️ {no_normalizados} autores no normalizados. "
            "Crea perfiles con:[/yellow]"
        )
        rich.print('[yellow]  oc generate profile "Nombre del autor"[/yellow]')
    if any(estado == "⏳ Pendiente" for _, _, estado, _ in filas):
        rich.print(f"\n[yellow]Para aplicar los cambios:[/yellow] oc rename-pdfs {directorio} --apply")

def _procesar_pdf(
    ruta: str, config: AppConfig, llm: Any
) -> tuple[DocumentoMetadata, Path, str]:
    """Run the full PDF pipeline for one file and return (doc, destino, hash).

    ``convertir_pdf`` builds its error messages with ``ruta.name``, so it
    receives a ``Path``; passing a plain string raised
    ``'str' object has no attribute 'name'`` on conversion failures.
    """
    cuerpo, crudo = convertir_pdf(Path(ruta))
    hash_crudo = guardar_crudo(crudo, RAW)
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
    sugerido = sugerir_id_desde_nombre(Path(ruta))
    if sugerido:
        doc = doc.model_copy(update={"id": sugerido})
    destino = _escribir_documento(doc, cuerpo)
    return doc, destino, hash_crudo


def _procesar_url(
    url: str, config: AppConfig, llm: Any
) -> tuple[DocumentoMetadata, Path, str]:
    """Run the full URL pipeline for one URL and return (doc, destino, hash)."""
    cuerpo, crudo = convertir_url(url)
    hash_crudo = guardar_crudo(crudo, RAW)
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
    return doc, destino, hash_crudo


def _ejecutar_lote(
    pares: List[tuple],
    procesar: Callable[..., tuple],
    config: AppConfig,
    llm: Any,
    titulo: str,
    al_fallar: Optional[Callable[[str, Exception], bool]] = None,
) -> None:
    """Process ``(etiqueta, valor)`` pairs, rendering progress and a final table.

    One element failing does not abort the batch: the error is shown in its row
    and the command exits with code 1 if anything failed. ``al_fallar`` is an
    optional hook invoked with ``(valor, excepción)``; returning ``True`` means
    the asset was quarantined and is counted in the closing summary.
    """
    resultados: List[tuple] = []
    ingestados = 0
    con_errores = 0
    cuarentenados = 0

    for etiqueta, valor in pares:
        rich.print(f"[dim]• Procesando {etiqueta}…[/dim]")
        try:
            doc, _, _ = procesar(valor, config, llm)
        except Exception as exc:  # lote: un fallo no debe abortar el resto
            con_errores += 1
            mensaje = " ".join(str(exc).split())
            resultados.append((etiqueta, "-", "-", f"[red]error[/red]: {mensaje}"))
            if al_fallar is not None and al_fallar(valor, exc):
                cuarentenados += 1
        else:
            ingestados += 1
            resultados.append(
                (etiqueta, doc.id, doc.titulo, "[green]✓ ingerido[/green]")
            )

    tabla = Table(title=titulo)
    tabla.add_column("Origen")
    tabla.add_column("ID")
    tabla.add_column("Título")
    tabla.add_column("Estado")
    for fila in resultados:
        tabla.add_row(*fila)
    rich.print(tabla)
    rich.print(
        f"Ingeridos: [bold]{ingestados}[/bold] · Con errores: [bold]{con_errores}[/bold]"
    )
    if cuarentenados:
        rich.print(
            f"[yellow]{cuarentenados} archivos movidos a raw/failed/ "
            "para revisión manual.[/yellow]"
        )

    if con_errores:
        raise typer.Exit(code=1)


def _destino_cuarentena(nombre: str) -> Path:
    """Free path under ``raw/failed/`` for ``nombre`` (numeric suffix on clash)."""
    base = Path(RAW) / "failed"
    destino = base / nombre
    if not destino.exists():
        return destino
    tallo = Path(nombre).stem
    sufijo = Path(nombre).suffix
    contador = 1
    while (base / f"{tallo}-{contador}{sufijo}").exists():
        contador += 1
    return base / f"{tallo}-{contador}{sufijo}"


def _cuarentenar_pdf(valor: str, exc: Exception) -> bool:
    """Warn about a failed PDF and move the original to ``raw/failed/``.

    Spec: openspec/changes/2026-12-13-fix-ingest-batch-and-quarantine/specs/cli-layer/spec.md
    """
    ruta = Path(valor)
    mensaje = " ".join(str(exc).split())
    rich.print(f"[yellow]⚠️ Falló {ruta.name}: {mensaje}[/yellow]")
    if not ruta.is_file():
        return False
    destino = _destino_cuarentena(ruta.name)
    try:
        destino.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(ruta), str(destino))
    except OSError as error:
        rich.print(
            f"[yellow]No se pudo mover {ruta.name} a la cuarentena: {error}[/yellow]"
        )
        return False
    return True


def _urls_desde_txt(ruta: Path) -> List[str]:
    """Read one URL per line, ignoring blank lines and ``#`` comments."""
    urls: List[str] = []
    for linea in ruta.read_text(encoding="utf-8").splitlines():
        url = linea.strip()
        if url and not url.startswith("#"):
            urls.append(url)
    return urls


@ingest_app.command("pdf")
@_manejar_errores
def ingest_pdf(
    rutas: List[Path] = typer.Argument(
        ..., help="Archivos PDF o directorios con PDFs"
    )
) -> None:
    """Convierte PDF(s), extrae metadatos y guarda los documentos en 00_inbox/."""
    if len(rutas) == 1 and not rutas[0].is_dir():
        archivo = rutas[0]
        if not archivo.is_file():
            raise FileNotFoundError(f"No existe el archivo: {archivo}")
        config = load_config()
        llm = crear_llm(config)
        doc, destino, hash_crudo = _procesar_pdf(str(archivo), config, llm)
        _mostrar_resumen(doc, destino, hash_crudo)
        return

    archivos: List[Path] = []
    for ruta in rutas:
        if ruta.is_dir():
            archivos.extend(sorted(ruta.glob("*.pdf")))
        else:
            archivos.append(ruta)
    if not archivos:
        encontrados = ", ".join(str(ruta) for ruta in rutas)
        raise ValueError(f"No se encontraron archivos .pdf en: {encontrados}")

    config = load_config()
    llm = crear_llm(config)
    _ejecutar_lote(
        [(archivo.name, str(archivo)) for archivo in archivos],
        _procesar_pdf,
        config,
        llm,
        titulo="Ingesta por lote",
        al_fallar=_cuarentenar_pdf,
    )


@ingest_app.command("url")
@_manejar_errores
def ingest_url(
    ruta: str = typer.Argument(..., help="URL o archivo .txt con una URL por línea")
) -> None:
    """Extrae URL(s), extrae metadatos y guarda los documentos en 00_inbox/."""
    es_url = ruta.startswith(("http://", "https://"))

    if not es_url and ruta.lower().endswith(".txt"):
        archivo = Path(ruta)
        if not archivo.is_file():
            raise FileNotFoundError(f"No existe el archivo: {ruta}")
        urls = _urls_desde_txt(archivo)
        if not urls:
            raise ValueError(f"El archivo '{ruta}' no contiene URLs")

        config = load_config()
        llm = crear_llm(config)
        _ejecutar_lote(
            [(url, url) for url in urls],
            _procesar_url,
            config,
            llm,
            titulo="Ingesta por lote",
        )
        return

    if Path(ruta).is_dir():
        raise ValueError(
            f"'{ruta}' es un directorio. Para ingerir varias URLs pasa un archivo "
            ".txt con una URL por línea."
        )

    config = load_config()
    llm = crear_llm(config)
    doc, destino, hash_crudo = _procesar_url(ruta, config, llm)
    _mostrar_resumen(doc, destino, hash_crudo)


generate_app = typer.Typer(help="Generar artefactos curados en _meta/")
app.add_typer(generate_app, name="generate")


export_app = typer.Typer(help="Exportar el vault a otros formatos.")
app.add_typer(export_app, name="export")

import_app = typer.Typer(help="Importar artefactos compartidos a la wiki.")
app.add_typer(import_app, name="import")

queue_app = typer.Typer(help="Gestionar la cola de intenciones (_meta/queue.md).")
app.add_typer(queue_app, name="queue")


@export_app.command("obsidian")
@_manejar_errores
def export_obsidian(
    output: Optional[Path] = typer.Option(
        None,
        "--output",
        help="Carpeta de salida (por defecto '_export/obsidian').",
    ),
    clean: bool = typer.Option(
        False,
        "--clean",
        help="Elimina los '*.md' existentes en la salida antes de exportar.",
    ),
) -> None:
    """Exporta una copia navegable del vault para Obsidian."""
    salida = output if output is not None else Path("_export") / "obsidian"
    exportados, omitidos = exportar_obsidian(Path.cwd(), salida, clean=clean)
    if exportados == 0:
        rich.print("[yellow]No hay documentos válidos que exportar[/yellow]")
        return
    rich.print(f"[green]✓ {exportados} documentos exportados a {salida}[/green]")
    if omitidos > 0:
        rich.print(
            f"[yellow]Aviso: {omitidos} documentos con frontmatter inválido omitidos[/yellow]"
        )


def _resolver_perfiles_export(
    nombres: List[str], perfiles_dir: Path
) -> List[Path]:
    """Resuelve nombres de entidad a rutas de perfil (all-or-nothing)."""
    from core.generation.profile_merger import _leer_perfil

    rutas: List[Path] = []
    vistos: set[str] = set()
    for nombre in nombres:
        slug = DocumentoMetadata.generar_id(nombre)
        candidato = perfiles_dir / f"{slug}.md"
        if not candidato.is_file():
            candidato = None
            for ruta in sorted(perfiles_dir.glob("*.md")):
                try:
                    perfil = _leer_perfil(ruta)
                except (OSError, ValueError, yaml.YAMLError):
                    continue
                if perfil.entidad.casefold() == nombre.casefold():
                    candidato = ruta
                    break
        if candidato is None or not candidato.is_file():
            raise ValueError(f"No se encontró el perfil '{nombre}'.")
        clave = str(candidato.resolve())
        if clave in vistos:
            continue
        vistos.add(clave)
        rutas.append(candidato)
    return rutas


@export_app.command("profiles")
@_manejar_errores
def export_profiles(
    nombres: Optional[List[str]] = typer.Argument(
        None, help="Nombres de entidades a exportar"
    ),
    all_profiles: bool = typer.Option(
        False,
        "--all",
        help="Exportar todos los perfiles de _meta/perfiles/",
    ),
    strip_references: bool = typer.Option(
        False,
        "--strip-references",
        help="Vaciar la sección de referencias locales en el paquete",
    ),
    output: Optional[Path] = typer.Option(
        None,
        "--output",
        "-o",
        help="Ruta del paquete (por defecto '_export/perfiles.tar.gz').",
    ),
) -> None:
    """Exporta perfiles a un paquete .tar.gz compartible."""
    from core.generation.packaging import empaquetar_perfiles

    if not Path(META).is_dir():
        raise FileNotFoundError(
            "No se encontró '_meta/'. Ejecuta 'oc init' primero."
        )
    seleccion = list(nombres or [])
    if all_profiles and seleccion:
        raise ValueError("No combines nombres con --all.")
    if not all_profiles and not seleccion:
        raise ValueError("Debes indicar entidades o usar --all.")

    perfiles_dir = Path(META) / "perfiles"
    if all_profiles:
        rutas = (
            sorted(perfiles_dir.glob("*.md")) if perfiles_dir.is_dir() else []
        )
        if not rutas:
            rich.print("[yellow]No hay perfiles para exportar[/yellow]")
            return
    else:
        if not perfiles_dir.is_dir():
            # permitirá resolver y fallar por nombre concreto
            perfiles_dir.mkdir(parents=True, exist_ok=True)
        rutas = _resolver_perfiles_export(seleccion, perfiles_dir)

    salida = output if output is not None else Path("_export") / "perfiles.tar.gz"
    resultado = empaquetar_perfiles(rutas, salida, strip_references)
    mensaje = f"✓ {resultado.perfiles} perfiles exportados a {salida}"
    if strip_references:
        mensaje += " · referencias vaciadas"
    rich.print(f"[green]{mensaje}[/green]")


@import_app.command("profiles")
@_manejar_errores
def import_profiles(
    archivo: Path = typer.Argument(..., help="Paquete .tar.gz a importar"),
) -> None:
    """Importa perfiles desde un paquete .tar.gz."""
    from core.generation.packaging import desempaquetar_perfiles

    if not Path(META).is_dir():
        raise FileNotFoundError(
            "No se encontró '_meta/'. Ejecuta 'oc init' primero."
        )
    try:
        resultado = desempaquetar_perfiles(archivo, Path(META) / "perfiles")
    except (tarfile.TarError, json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise ValueError(f"Paquete inválido: {exc}") from None
    if not resultado.nuevos and not resultado.fusionados:
        rich.print("[yellow]No hay perfiles nuevos que importar.[/yellow]")
        return
    rich.print(
        f"[green]✓ Importados: {len(resultado.nuevos)} nuevos · "
        f"{len(resultado.fusionados)} fusionados[/green]"
    )


def _documentos_del_proyecto() -> List[Path]:
    """Markdown files in 00_inbox/ and 10_docs/, or an actionable error."""
    from core.query import rutas_documentos

    return rutas_documentos(Path.cwd())


@generate_app.command("glossary")
@_manejar_errores
def generate_glossary(
    retry_failed: bool = typer.Option(
        False,
        "--retry-failed",
        help="Regenera solo los términos con placeholder del glosario existente.",
    ),
) -> None:
    """Genera _meta/glosario.md con definiciones y referencias a los documentos."""
    documentos = _documentos_del_proyecto()
    if not documentos:
        rich.print(
            "[yellow]No hay documentos en '00_inbox/' ni '10_docs/'.[/yellow] "
            "No se generó el glosario."
        )
        raise typer.Exit(code=0)

    parseados: List[tuple] = []
    invalidos = 0
    for archivo in documentos:
        try:
            doc = DocumentoMetadata.desde_markdown(
                archivo.read_text(encoding="utf-8")
            )
        except (ValueError, ValidationError) as exc:
            invalidos += 1
            detalle = " ".join(str(exc).split())
            rich.print(f"[yellow]Omitido:[/yellow] {archivo} ({detalle})")
        else:
            parseados.append((doc, archivo))

    if not parseados:
        rich.print(
            "[yellow]Ningún documento válido.[/yellow] No se generó el glosario."
        )
        raise typer.Exit(code=0)

    config = load_config()
    llm = crear_llm(config)

    entradas = agrupar_conceptos(parseados)
    if not entradas:
        rich.print(
            "[yellow]Los documentos no declaran conceptos.[/yellow] "
            "No se generó el glosario."
        )
        raise typer.Exit(code=0)

    destino = Path(META) / "glosario.md"
    pendientes = entradas
    if retry_failed:
        if not destino.is_file():
            raise FileNotFoundError(
                "No existe '_meta/glosario.md'. Ejecuta 'oc generate glossary' primero."
            )
        existentes = parsear_glosario(destino.read_text(encoding="utf-8"))
        pendientes = []
        for entrada in entradas:
            definicion = existentes.get(entrada.clave)
            if definicion is None or definicion.strip() == PLACEHOLDER:
                pendientes.append(entrada)
            else:
                entrada.definicion = definicion
        if not pendientes:
            rich.print(
                "[yellow]No hay términos fallidos.[/yellow] "
                "El glosario existente está completo."
            )
            raise typer.Exit(code=0)

    columnas = Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        MofNCompleteColumn(),
    )
    fallos: List[str] = []
    with columnas as progreso:
        descripcion = (
            "Regenerando definiciones"
            if retry_failed
            else "Generando definiciones"
        )
        tarea = progreso.add_task(descripcion, total=len(pendientes))

        def _avanzar(termino: str, ok: bool) -> None:
            progreso.update(tarea, advance=1)

        fallos.extend(generar_definiciones(pendientes, llm, on_progress=_avanzar))

    destino.parent.mkdir(parents=True, exist_ok=True)
    generado_en = datetime.now(timezone.utc)
    destino.write_text(
        renderizar_markdown(entradas, generado_en, base=destino.parent),
        encoding="utf-8",
    )

    if invalidos:
        rich.print(f"[yellow]Documentos omitidos:[/yellow] {invalidos}")
    if retry_failed:
        rich.print(
            f"Reintento: [bold]{len(pendientes) - len(fallos)}[/bold] de "
            f"{len(pendientes)} términos regenerados · "
            f"{len(entradas)} términos · {destino}"
        )
    else:
        rich.print(
            f"Glosario: [bold]{len(entradas)}[/bold] términos · "
            f"{len(parseados)} documentos · {destino}"
        )
    if fallos:
        rich.print(f"[yellow]Definiciones fallidas:[/yellow] {len(fallos)}")
        for fallo in fallos:
            rich.print(f"[yellow]-[/yellow] {fallo}")
        raise typer.Exit(code=1)


def _variantes_desde_flags(
    nombre_entidad: str, variantes: Optional[str], auto_variantes: bool
) -> Optional[List[str]]:
    """Variantes nuevas pedidas por flags; ``None`` si no se pasó ninguno.

    Spec: openspec/changes/2026-12-13-add-force-flag-to-generate-profile/specs/cli-layer/spec.md
    """
    manuales = [
        parte.strip() for parte in (variantes or "").split(",") if parte.strip()
    ]
    automaticas = (
        generar_variantes_automaticas(nombre_entidad) if auto_variantes else []
    )
    if automaticas and manuales:
        return mergear_variantes(automaticas, manuales)
    if automaticas or manuales:
        return automaticas or manuales
    return None


@generate_app.command("profile")
@_manejar_errores
def generate_profile(
    nombre_entidad: str = typer.Argument(..., help="Nombre de la entidad a perfilar"),
    quick: bool = typer.Option(
        False,
        "--quick",
        help="Una sola llamada al LLM (para entidades con 1-2 menciones)",
    ),
    force: bool = typer.Option(
        False,
        "--force",
        "--standalone",
        help=(
            "Crea el esqueleto del perfil sin buscar menciones ni llamar al LLM "
            "(útil antes de ingerir los documentos)"
        ),
    ),
    skip_existing: bool = typer.Option(
        False,
        "--skip-existing",
        "--if-missing",
        help=(
            "Crea el perfil solo si no existe; si ya existe, no lo toca "
            "(sin menciones ni LLM cuando falta)"
        ),
    ),
    variantes: Optional[str] = typer.Option(
        None,
        "--variantes",
        help="Variantes del nombre separadas por comas (se mergean con las existentes)",
    ),
    auto_variantes: bool = typer.Option(
        False,
        "--auto-variantes",
        help="Genera variantes automáticas del nombre (iniciales, apellido, case)",
    ),
) -> None:
    """Genera _meta/perfiles/<slug>.md con las menciones de una entidad."""
    slug = DocumentoMetadata.generar_id(nombre_entidad)
    if not slug or not any(caracter.isalnum() for caracter in slug):
        raise ValueError(f"Nombre de entidad no válido: '{nombre_entidad}'.")

    documentos = _documentos_del_proyecto()
    destino = Path(META) / "perfiles" / f"{slug}.md"
    if skip_existing and destino.exists():
        rich.print(
            f"[yellow]Perfil {escape(nombre_entidad)}: ya existe, "
            "omitido.[/yellow]"
        )
        return

    if force or skip_existing:
        # Sin búsqueda de menciones, sin LLM y sin config.yaml.
        secciones: Secciones = {clave: None for clave in SECCIONES}
        destino.parent.mkdir(parents=True, exist_ok=True)
        generado_en = datetime.now(timezone.utc)
        destino.write_text(
            renderizar_perfil(
                nombre_entidad,
                secciones,
                [],
                generado_en,
                base=destino.parent,
                variantes_nuevas=_variantes_desde_flags(
                    nombre_entidad, variantes, auto_variantes
                ),
            ),
            encoding="utf-8",
        )
        rich.print(
            f"Perfil: [bold]{escape(nombre_entidad)}[/bold] · "
            "Perfil creado en modo standalone (sin documentos ingeridos) · "
            f"{destino}"
        )
        return

    parseados: List[tuple] = []
    invalidos = 0
    for archivo in documentos:
        try:
            doc = DocumentoMetadata.desde_markdown(
                archivo.read_text(encoding="utf-8")
            )
        except (ValueError, ValidationError) as exc:
            invalidos += 1
            detalle = " ".join(str(exc).split())
            rich.print(f"[yellow]Omitido:[/yellow] {archivo} ({detalle})")
        else:
            parseados.append((doc, archivo))

    menciones = buscar_menciones(nombre_entidad, parseados)
    if not menciones:
        if invalidos:
            rich.print(f"[yellow]Documentos omitidos:[/yellow] {invalidos}")
        rich.print(
            f"[red]No se encontró '{escape(nombre_entidad)}' en ningún "
            "documento.[/red] Revisa la ortografía o ingiere más documentos."
        )
        raise typer.Exit(code=2)

    config = load_config()
    llm = crear_llm(config)
    contexto = construir_contexto_perfil(menciones)
    obras_metadatos = extraer_obras_de_metadatos(
        nombre_entidad, [doc for doc, _ in parseados]
    )

    columnas = Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        MofNCompleteColumn(),
    )
    with columnas as progreso:
        tarea = progreso.add_task(
            "Generando secciones del perfil", total=1 if quick else 3
        )

        def _avanzar(seccion: str, ok: bool) -> None:
            progreso.update(tarea, advance=1)

        def _avisar(mensaje: str) -> None:
            rich.print(f"[yellow]Aviso:[/yellow] {mensaje}")

        secciones, fallos = generar_secciones(
            nombre_entidad,
            contexto,
            llm,
            on_progress=_avanzar,
            rapido=quick,
            obras_metadatos=obras_metadatos,
            on_aviso=_avisar,
            documentos=[doc for doc, _ in parseados],
        )

    variantes_nuevas = _variantes_desde_flags(nombre_entidad, variantes, auto_variantes)

    destino.parent.mkdir(parents=True, exist_ok=True)
    generado_en = datetime.now(timezone.utc)
    destino.write_text(
        renderizar_perfil(
            nombre_entidad,
            secciones,
            menciones,
            generado_en,
            base=destino.parent,
            variantes_nuevas=variantes_nuevas,
        ),
        encoding="utf-8",
    )

    total_menciones = sum(mencion.conteo for mencion in menciones)
    if invalidos:
        rich.print(f"[yellow]Documentos omitidos:[/yellow] {invalidos}")
    rich.print(
        f"Perfil: [bold]{escape(nombre_entidad)}[/bold] · "
        f"{total_menciones} menciones en {len(menciones)} documentos · {destino}"
    )
    if fallos:
        rich.print(f"[yellow]Secciones fallidas:[/yellow] {len(fallos)}")
        for fallo in fallos:
            rich.print(f"[yellow]-[/yellow] {fallo}")
        raise typer.Exit(code=1)


def _resolver_libro_para_citas(consulta: str):
    """Document whose title/id matches ``consulta`` (exact slug, then substring).

    Returns ``None`` when nothing matches. Uses only public query helpers.
    """
    from core.query import listar_documentos

    aguja = slugificar(consulta)
    if not aguja:
        return None
    resumenes = listar_documentos(Path.cwd())
    for resumen in resumenes:
        if aguja == resumen.id or aguja == slugificar(resumen.titulo):
            return resumen
    if len(aguja) < 3:
        return None
    for resumen in resumenes:
        if aguja in slugificar(resumen.titulo):
            return resumen
    return None


@generate_app.command("quotes")
@_manejar_errores
def generate_quotes(
    consulta: str = typer.Argument(
        ..., help="Título/id de un libro o un tema a buscar"
    ),
    book: bool = typer.Option(False, "--book", help="Forzar modo libro"),
    topic: bool = typer.Option(False, "--topic", help="Forzar modo tema"),
    output: Optional[str] = typer.Option(
        None, "--output", help="Ruta del archivo de salida"
    ),
) -> None:
    """Genera _meta/citas/<slug>.md con citas textuales verificadas."""
    if book and topic:
        raise ValueError("Las opciones --book y --topic son mutuamente excluyentes.")
    slug = slugificar(consulta)
    if not slug:
        raise ValueError(f"Consulta no válida: '{consulta}'.")

    _documentos_del_proyecto()

    resumen = None if topic else _resolver_libro_para_citas(consulta)
    if book and resumen is None:
        raise FileNotFoundError(f"No existe el documento '{consulta}'.")
    modo = "libro" if resumen is not None else "tema"

    config = load_config()
    llm = crear_llm(config)

    try:
        if resumen is not None:
            citas = extraer_citas_libro(Path.cwd(), resumen.id, llm)
        else:
            citas = extraer_citas_tema(Path.cwd(), consulta, llm)
    except (OSError, ValueError):
        raise
    except Exception as exc:  # fallo del proveedor LLM
        raise ValueError(f"Fallo al extraer citas: {exc}") from exc

    if not citas:
        rich.print(
            "[yellow]No se encontraron citas verificables sobre "
            f"'{escape(consulta)}'[/yellow]"
        )
        raise typer.Exit(code=0)

    destino = Path(output) if output else Path(META) / "citas" / f"{slug}.md"
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(
        renderizar_citas(
            citas,
            consulta,
            datetime.now(timezone.utc),
            modo=modo,
            documento_origen=resumen.titulo if resumen is not None else None,
            base=destino.parent,
        ),
        encoding="utf-8",
    )
    rich.print(
        f"[green]✓ {len(citas)} citas verificadas guardadas en "
        f"{escape(str(destino))}[/green]"
    )


@generate_app.command("criterion")
@_manejar_errores
def generate_criterion(
    titulo: str = typer.Argument(..., help="Título del criterio"),
    nivel: str = typer.Option(
        ...,
        "--nivel",
        help="Nivel: preferencia, obligacion, restriccion o excepcion",
    ),
    ambito: Optional[str] = typer.Option(
        None, "--ambito", help="Ámbito de aplicación (opcional)"
    ),
    descripcion: Optional[str] = typer.Option(
        None, "--descripcion", help="Primer párrafo del criterio (opcional)"
    ),
) -> None:
    """Crea un criterio en 00_inbox/ sin leer config.yaml ni usar el LLM."""
    if nivel not in NIVELES_CRITERIO:
        raise ValueError(
            f"Nivel inválido: '{nivel}'. Usa: " + ", ".join(NIVELES_CRITERIO) + "."
        )
    destino = crear_criterio(
        Path.cwd(), titulo, nivel, ambito=ambito, descripcion=descripcion
    )
    ruta_relativa = destino.relative_to(Path.cwd()).as_posix()
    rich.print(
        f"[green]✓ Criterio '{destino.stem}' creado en {ruta_relativa}[/green]"
    )


def _leer_indice(ruta: Path) -> List[str]:
    """Read one chapter title per line; blank lines and ``#`` comments are skipped."""
    titulos: List[str] = []
    for linea in ruta.read_text(encoding="utf-8").splitlines():
        limpia = linea.strip()
        if not limpia or limpia.startswith("#"):
            continue
        titulos.append(limpia)
    return titulos


@app.command("split")
@_manejar_errores
def split(
    documento: str = typer.Argument(..., help="ID o nombre del documento"),
    llm: bool = typer.Option(
        False, "--llm", help="Usar el LLM en lugar de la heurística"
    ),
    pattern: Optional[str] = typer.Option(
        None,
        "--pattern",
        help="Regex personalizado (reemplaza los patrones por defecto)",
    ),
    from_index: Optional[str] = typer.Option(
        None,
        "--from-index",
        help="Fichero con un título de capítulo por línea",
    ),
    dry_run: bool = typer.Option(
        False, "--dry-run", help="Solo mostrar dónde dividiría"
    ),
    output: Optional[str] = typer.Option(
        None, "--output", help="Carpeta de salida en lugar de <id>/"
    ),
) -> None:
    """Divide un documento largo en capítulos dentro de una carpeta."""
    from core.generation.split import (
        detectar_secciones,
        detectar_secciones_desde_indices,
        dividir_en_capitulos,
    )
    from core.query import leer_documento

    if from_index is not None and (llm or pattern is not None):
        raise ValueError(
            "--from-index no puede combinarse con --llm ni --pattern."
        )

    base = Path.cwd()
    titulos_indice: Optional[List[str]] = None
    if from_index is not None:
        titulos_indice = _leer_indice(Path(from_index))
        if not titulos_indice:
            rich.print(
                f"[yellow]El índice '{escape(from_index)}' "
                "no contiene ningún título.[/yellow]"
            )
            raise typer.Exit(code=0)

    doc, cuerpo = leer_documento(base, documento)
    estrategia = "llm" if llm else "heuristica"

    def _proveedor():
        if not llm:
            return None
        return crear_llm(load_config())

    def _mostrar_puntos(puntos) -> None:
        for punto in puntos:
            rich.print(f"· {punto.posicion} — {escape(punto.titulo_seccion)}")
        rich.print(
            f"Se detectaron [bold]{len(puntos)}[/bold] secciones en "
            f"'{escape(doc.titulo)}'."
        )

    if titulos_indice is not None:
        puntos = detectar_secciones_desde_indices(cuerpo, titulos_indice)
        encontrados = {punto.titulo_seccion for punto in puntos}
        for titulo in titulos_indice:
            if titulo not in encontrados:
                rich.print(
                    f"[yellow]Aviso: no se encontró '{escape(titulo)}' "
                    "en el cuerpo[/yellow]"
                )
        if not puntos:
            rich.print(
                "[yellow]No se encontró ningún título del índice en "
                f"'{escape(documento)}'[/yellow]"
            )
            raise typer.Exit(code=0)
    elif dry_run:
        puntos = detectar_secciones(
            cuerpo, estrategia, llm=_proveedor(), patron=pattern
        )
        if not puntos:
            rich.print(
                "[yellow]No se detectaron secciones en "
                f"'{escape(documento)}'[/yellow]"
            )
            raise typer.Exit(code=0)

    if dry_run:
        _mostrar_puntos(puntos)
        raise typer.Exit(code=0)

    try:
        rutas = dividir_en_capitulos(
            base,
            doc.id,
            estrategia,
            llm=_proveedor(),
            patron=pattern,
            salida=Path(output) if output else None,
            titulos_indice=titulos_indice,
        )
    except (OSError, ValueError):
        raise
    except Exception as exc:  # fallo del proveedor LLM
        raise ValueError(f"Fallo al dividir el documento: {exc}") from exc

    if not rutas:
        rich.print(
            f"[yellow]No se detectaron secciones en '{escape(documento)}'[/yellow]"
        )
        raise typer.Exit(code=0)

    destino = rutas[0].parent
    rich.print(
        f"[green]✓ {len(rutas)} capítulos creados en "
        f"{escape(str(destino))}[/green]"
    )


def _es_interactivo() -> bool:
    """True when stdin is attached to an interactive terminal."""
    return sys.stdin.isatty()


def agrupar_por_hash(
    archivos: List[Path],
) -> List[tuple[str, List[tuple[DocumentoMetadata, Path]]]]:
    """Group documents sharing a non-null ``hash_cuerpo`` (2+ per group).

    Documents without valid frontmatter or without a body hash are reported
    with a yellow warning and skipped instead of aborting the command.
    """
    grupos: Dict[str, List[tuple[DocumentoMetadata, Path]]] = {}
    for archivo in archivos:
        try:
            doc = DocumentoMetadata.desde_markdown(
                archivo.read_text(encoding="utf-8")
            )
        except (OSError, ValueError, ValidationError) as exc:
            detalle = " ".join(str(exc).split())
            rich.print(f"[yellow]Omitido:[/yellow] {archivo} ({detalle})")
            continue
        if not doc.hash_cuerpo:
            rich.print(f"[yellow]Omitido:[/yellow] {archivo} (sin hash_cuerpo)")
            continue
        grupos.setdefault(doc.hash_cuerpo, []).append((doc, archivo))
    return [
        (hash_cuerpo, sorted(filas, key=lambda fila: fila[1].name))
        for hash_cuerpo, filas in sorted(grupos.items())
        if len(filas) >= 2
    ]


def _hash_corto(hash_cuerpo: str) -> str:
    return hash_cuerpo if len(hash_cuerpo) <= 15 else f"{hash_cuerpo[:15]}..."


def _linea_archivo(
    indice: int, doc: DocumentoMetadata, ruta: Path, marca: str
) -> List[str]:
    fecha = doc.fecha_creacion.date().isoformat()
    return [
        f"{marca} [bold]{indice}[/bold]. {escape(ruta.name)}",
        f"     Creado: {fecha} · Título: \"{escape(doc.titulo)}\"",
    ]


def _mostrar_plan_grupo(
    numero: int,
    hash_cuerpo: str,
    grupo: List[tuple[DocumentoMetadata, Path]],
    conservado: Path,
) -> None:
    lineas: List[str] = []
    for indice, (doc, ruta) in enumerate(grupo, start=1):
        marca = "◉" if ruta == conservado else "○"
        lineas.extend(_linea_archivo(indice, doc, ruta, marca))
    rich.print(
        Panel(
            "\n".join(lineas),
            title=f"Grupo {numero} (hash: {_hash_corto(hash_cuerpo)})",
            subtitle="Plan de deduplicación",
        )
    )


def _seleccionar_conservado(
    numero: int,
    hash_cuerpo: str,
    grupo: List[tuple[DocumentoMetadata, Path]],
) -> tuple[DocumentoMetadata, Path]:
    lineas: List[str] = []
    for indice, (doc, ruta) in enumerate(grupo, start=1):
        lineas.extend(_linea_archivo(indice, doc, ruta, "○"))
    rich.print(
        Panel(
            "\n".join(lineas),
            title=f"Grupo {numero} (hash: {_hash_corto(hash_cuerpo)})",
            subtitle="Los archivos no seleccionados serán eliminados.",
        )
    )
    eleccion = Prompt.ask(
        "¿Qué archivo conservar?",
        choices=[str(indice) for indice in range(1, len(grupo) + 1)],
        default="1",
        show_choices=False,
    )
    return grupo[int(eleccion) - 1]


def _mas_antiguo(
    grupo: List[tuple[DocumentoMetadata, Path]],
) -> tuple[DocumentoMetadata, Path]:
    return min(grupo, key=lambda fila: (fila[0].fecha_creacion, fila[1].name))


OPCIONES_CHECKNAMES = (
    "Mantener nombre actual",
    "Cambiar nombre completamente",
    "Modificar nombre actual",
    "Saltar este archivo",
    "Salir del comando",
)


def _vista_contenido(ruta: Path, lineas: int) -> str:
    """Body without frontmatter, limited to ``lineas`` lines."""
    texto = ruta.read_text(encoding="utf-8")
    partes = texto.split("---", 2)
    cuerpo = partes[2] if len(partes) == 3 else texto
    todas = cuerpo.strip("\n").splitlines()
    vista = "\n".join(todas[:lineas])
    if len(todas) > lineas:
        vista += "\n…"
    return vista or "(documento vacío)"


def _quitar_extension_md(nombre: str) -> str:
    return nombre[:-3] if nombre.lower().endswith(".md") else nombre


def _validar_nombre(
    nombre: str, actual: Optional[str] = None, permitir_igual: bool = False
) -> Optional[str]:
    """Return an error message for an unusable file stem, or ``None``."""
    if not nombre.strip():
        return "el nombre no puede estar vacío"
    if CARACTERES_PELIGROSOS.search(nombre):
        return "el nombre contiene caracteres no permitidos"
    if nombre.endswith(" ") or nombre.endswith("_"):
        return "el nombre no puede terminar en espacio ni en guion bajo"
    if actual is not None and nombre == actual and not permitir_igual:
        return "el nuevo nombre es igual al actual"
    return None


def _id_frontmatter(texto: str) -> Optional[str]:
    """Read the ``id`` field from a document's frontmatter, if present."""
    partes = texto.split("---", 2)
    if len(partes) != 3:
        return None
    for linea in partes[1].splitlines():
        if linea.strip().startswith("id:"):
            return linea.split(":", 1)[1].strip()
    return None


def _actualizar_id_frontmatter(ruta: Path, nuevo_id: str) -> bool:
    """Rewrite the frontmatter ``id:`` so it matches the renamed file."""
    texto = ruta.read_text(encoding="utf-8")
    partes = texto.split("---", 2)
    if len(partes) != 3:
        return False
    bloque, reemplazos = re.subn(
        r"(?m)^id:.*$", f"id: {nuevo_id}", partes[1], count=1
    )
    if not reemplazos:
        return False
    ruta.write_text(
        partes[0] + "---" + bloque + "---" + partes[2], encoding="utf-8"
    )
    return True


def _solicitar_destino(
    origen: Path, actual: str, cambiar: bool
) -> Optional[Path]:
    """Ask for a target path; ``None`` means keep the current name."""
    while True:
        if cambiar:
            respuesta = Prompt.ask("Nuevo nombre (sin extensión .md)")
        else:
            respuesta = Prompt.ask(f"Nombre actual: {actual}", default=actual)
        stem = _quitar_extension_md(respuesta)
        error = _validar_nombre(
            stem, actual=actual, permitir_igual=not cambiar
        )
        if error:
            rich.print(f"[red]Error:[/red] {error}")
            continue
        if stem == actual:
            return None
        destino = origen.with_name(f"{stem}.md")
        if destino.exists():
            confirmacion = Prompt.ask(
                f"{escape(destino.name)} ya existe, ¿sobrescribir?",
                choices=["s", "n"],
                default="n",
            )
            if confirmacion != "s":
                continue
        return destino


@app.command("checknames")
@_manejar_errores
def checknames(
    dry_run: bool = typer.Option(
        False,
        "--dry-run",
        help="Mostrar los cambios sin renombrar archivos",
    ),
    directory: Optional[Path] = typer.Option(
        None,
        "--directory",
        help="Revisar solo los .md de este directorio",
    ),
    limit: Optional[int] = typer.Option(
        None,
        "--limit",
        help="Revisar solo los primeros N archivos",
    ),
) -> None:
    """Revisa y renombra a mano los documentos del proyecto."""
    if not _es_interactivo():
        rich.print(
            "[red]Error:[/red] checknames necesita un terminal interactivo "
            "para mostrar el menú. Ejecútalo directamente en tu terminal."
        )
        raise typer.Exit(code=2)

    if directory is not None:
        if not directory.is_dir():
            raise FileNotFoundError(f"No existe el directorio '{directory}'.")
        archivos = sorted(directory.glob("*.md"))
    else:
        archivos = _documentos_del_proyecto()

    if limit is not None:
        if limit < 1:
            raise ValueError("--limit debe ser 1 o mayor.")
        archivos = archivos[:limit]

    if not archivos:
        rich.print("No hay documentos para revisar.")
        return

    lineas = max(1, shutil.get_terminal_size().lines - 10)
    revisados = mantenidos = cambiados = modificados = saltados = 0

    for ruta in archivos:
        revisados += 1
        rich.print("═" * 67)
        rich.print(f"[bold]Archivo:[/bold] {escape(ruta.name)}")
        rich.print("═" * 67)
        rich.print(Panel(_vista_contenido(ruta, lineas)))
        for indice, texto in enumerate(OPCIONES_CHECKNAMES, start=1):
            rich.print(escape(f"[{indice}] {texto}"))
        opcion = Prompt.ask(
            "Opción", choices=["1", "2", "3", "4", "5"], show_choices=False
        )

        if opcion == "1":
            mantenidos += 1
            continue
        if opcion == "4":
            saltados += 1
            continue
        if opcion == "5":
            break

        id_actual = _id_frontmatter(ruta.read_text(encoding="utf-8")) or "(sin id)"
        destino = _solicitar_destino(ruta, ruta.stem, cambiar=opcion == "2")
        if destino is None:
            mantenidos += 1
            continue

        nuevo_id = slugificar(destino.stem)
        if opcion == "2":
            cambiados += 1
        else:
            modificados += 1

        if dry_run:
            rich.print(
                f"[yellow]Se renombraría:[/yellow] {escape(ruta.name)} → "
                f"{escape(destino.name)}"
            )
            rich.print(
                "[yellow]Se actualizaría también el id del frontmatter:"
                f"[/yellow] {escape(id_actual)} → {escape(nuevo_id)}"
            )
            continue

        if destino.exists():
            destino.unlink()
        ruta.rename(destino)
        _actualizar_id_frontmatter(destino, nuevo_id)
        rich.print(
            f"[green]Renombrado:[/green] {escape(ruta.name)} → "
            f"{escape(destino.name)}"
        )

    rich.print("═" * 67)
    rich.print("Resumen:")
    rich.print(f"- Archivos revisados: {revisados}")
    rich.print(f"- Nombres mantenidos: {mantenidos}")
    rich.print(f"- Nombres cambiados: {cambiados}")
    rich.print(f"- Nombres modificados: {modificados}")
    rich.print(f"- Archivos saltados: {saltados}")
    rich.print("═" * 67)


@app.command("normalize")
@_manejar_errores
def normalize(
    ruta: Optional[Path] = typer.Argument(
        None,
        help="Archivo .md o directorio (por defecto 00_inbox y 10_docs)",
    ),
    page_numbering: bool = typer.Option(
        False,
        "--page-numbering",
        help="Solo eliminar la numeración de páginas",
    ),
    line_breaks: bool = typer.Option(
        False,
        "--line-breaks",
        help="Solo eliminar los saltos de línea artificiales",
    ),
    dry_run: bool = typer.Option(
        False,
        "--dry-run",
        help="Mostrar los cambios sin modificar archivos",
    ),
) -> None:
    """Limpia saltos de línea artificiales y numeración de páginas."""
    if ruta is not None:
        if ruta.is_file():
            archivos = [ruta]
        elif ruta.is_dir():
            archivos = sorted(ruta.glob("*.md"))
        else:
            raise FileNotFoundError(f"No existe la ruta '{ruta}'.")
    else:
        archivos = _documentos_del_proyecto()

    if not archivos:
        rich.print("No hay documentos para normalizar.")
        return

    if page_numbering and not line_breaks:
        limpiar = _eliminar_paginacion
    elif line_breaks and not page_numbering:
        limpiar = _unir_lineas
    else:
        limpiar = limpiar_contenido

    procesados = modificados = 0
    for archivo in archivos:
        procesados += 1
        contenido = archivo.read_text(encoding="utf-8")
        partes = contenido.split("---", 2)
        if len(partes) < 3:
            rich.print(
                f"[yellow]Omitido:[/yellow] {escape(str(archivo))} "
                "(sin frontmatter válido)"
            )
            continue

        cuerpo = partes[2]
        cuerpo_limpio = limpiar(cuerpo)
        if cuerpo_limpio == cuerpo.strip():
            continue

        modificados += 1
        if dry_run:
            diff = difflib.unified_diff(
                cuerpo.strip().splitlines(),
                cuerpo_limpio.splitlines(),
                fromfile=archivo.name,
                tofile=f"{archivo.name} (normalizado)",
                lineterm="",
            )
            rich.print(f"Se normalizaría: {escape(str(archivo))}")
            rich.print(Panel(escape("\n".join(diff))))
            continue

        archivo.write_text(
            partes[0]
            + "---"
            + partes[1]
            + "---\n\n"
            + cuerpo_limpio
            + "\n",
            encoding="utf-8",
        )
        actualizar_hash_cuerpo(archivo)
        rich.print(f"[green]Normalizado:[/green] {escape(str(archivo))}")

    rich.print(
        f"Archivos procesados: {procesados} · Modificados: {modificados}"
    )


@app.command("deduplicate")
@_manejar_errores
def deduplicate(
    remove_oldest: bool = typer.Option(
        False,
        "--remove-oldest",
        help="Eliminar duplicados automáticamente (mantener el más antiguo)",
    ),
    dry_run: bool = typer.Option(
        False,
        "--dry-run",
        help="Mostrar qué se eliminaría sin hacerlo",
    ),
) -> None:
    """Detecta documentos con el mismo hash_cuerpo y elimina los repetidos."""
    archivos = _documentos_del_proyecto()
    grupos = agrupar_por_hash(archivos)
    if not grupos:
        rich.print("No hay documentos duplicados.")
        return

    if not remove_oldest and not _es_interactivo():
        remove_oldest = True

    eliminados = 0
    for numero, (hash_cuerpo, grupo) in enumerate(grupos, start=1):
        if dry_run or remove_oldest:
            conservado = _mas_antiguo(grupo)
            _mostrar_plan_grupo(numero, hash_cuerpo, grupo, conservado[1])
        else:
            conservado = _seleccionar_conservado(numero, hash_cuerpo, grupo)

        borrados = [ruta for _, ruta in grupo if ruta != conservado[1]]
        if not dry_run:
            for ruta in borrados:
                ruta.unlink()
        eliminados += len(borrados)
        if not dry_run:
            nombres = ", ".join(escape(ruta.name) for ruta in borrados)
            rich.print(
                f"[green]Conservado:[/green] {escape(conservado[1].name)} · "
                f"[red]Eliminados:[/red] {nombres}"
            )

    restantes = len(_documentos_del_proyecto())
    if dry_run:
        rich.print(
            "Eliminados: 0 archivos · "
            f"Conservados: {restantes} archivos (--dry-run: no se eliminó nada)"
        )
        raise typer.Exit(code=1)
    rich.print(f"Eliminados: {eliminados} archivos · Conservados: {restantes} archivos")


@app.command("dedup")
@_manejar_errores
def dedup(
    directorio: Path = typer.Argument(
        ..., help="Directorio con los PDFs a comparar"
    ),
    threshold: float = typer.Option(
        85.0,
        "--threshold",
        help="Porcentaje mínimo de similitud, en (0, 100]",
    ),
    delete: bool = typer.Option(
        False,
        "--delete",
        help="Eliminar los duplicados conservando el nombre más limpio",
    ),
) -> None:
    """Detecta PDFs duplicados por similitud de contenido en un directorio."""
    from core.ingestion.dedup import detectar_duplicados, elegir_conservado

    if not directorio.exists():
        raise FileNotFoundError(f"No existe el directorio: {directorio}")
    if not directorio.is_dir():
        raise ValueError(f"No es un directorio: {directorio}")
    if not 0 < threshold <= 100:
        raise ValueError("--threshold debe ser mayor que 0 y como máximo 100.")

    pdfs = [ruta for ruta in directorio.glob("*.pdf") if ruta.is_file()]
    if not pdfs:
        rich.print("[yellow]No se encontraron archivos PDF.[/yellow]")
        return

    grupos, omitidos = detectar_duplicados(directorio, threshold)
    for nombre in omitidos:
        rich.print(
            f"[yellow]⚠️ No se pudo leer {escape(nombre)} (archivo omitido).[/yellow]"
        )

    if not grupos:
        rich.print("[yellow]No se encontraron duplicados.[/yellow]")
        return

    if not delete:
        tabla = Table(title="PDFs duplicados")
        tabla.add_column("Grupo")
        tabla.add_column("Archivo 1")
        tabla.add_column("Archivo 2")
        tabla.add_column("Similitud")
        tabla.add_column("Acción recomendada")
        for numero, grupo in enumerate(grupos, start=1):
            conservado = elegir_conservado(list(grupo.rutas))
            for par in grupo.pares:
                if par.ruta_b == conservado:
                    accion = (
                        f"Conservar {conservado.name} · eliminar {par.ruta_a.name}"
                    )
                elif par.ruta_a == conservado:
                    accion = (
                        f"Conservar {conservado.name} · eliminar {par.ruta_b.name}"
                    )
                else:
                    accion = f"Conservar {conservado.name}"
                tabla.add_row(
                    str(numero),
                    escape(par.ruta_a.name),
                    escape(par.ruta_b.name),
                    f"{par.similitud:.0f}%",
                    escape(accion),
                )
        rich.print(tabla)
        raise typer.Exit(code=1)

    eliminados = 0
    for numero, grupo in enumerate(grupos, start=1):
        conservado = elegir_conservado(list(grupo.rutas))
        borrados = [ruta for ruta in grupo.rutas if ruta != conservado]
        for ruta in borrados:
            ruta.unlink()
        eliminados += len(borrados)
        nombres = ", ".join(escape(ruta.name) for ruta in borrados)
        rich.print(
            f"[green]Grupo {numero} conservado:[/green] "
            f"{escape(conservado.name)} · [red]Eliminados:[/red] {nombres}"
        )

    rich.print(
        f"Eliminados: {eliminados} archivos · "
        f"Conservados: {len(pdfs) - eliminados} archivos"
    )


@app.command("merge-profiles")
@_manejar_errores
def merge_profiles(
    apply: bool = typer.Option(
        False,
        "--apply",
        help="Ejecutar las fusiones (dry-run por defecto)",
    ),
) -> None:
    """Detecta y unifica perfiles de autor duplicados en _meta/perfiles/."""
    from core.generation.profile_merger import (
        detectar_duplicados,
        fusionar_perfiles,
    )

    if not Path(META).is_dir():
        raise FileNotFoundError(
            "No se encontró '_meta/'. Ejecuta 'oc init' primero."
        )

    grupos, omitidos = detectar_duplicados(Path(META) / "perfiles")
    for nombre in omitidos:
        rich.print(
            f"[yellow]⚠️ No se pudo leer {escape(nombre)} (perfil omitido).[/yellow]"
        )

    if not grupos:
        rich.print("[yellow]No se encontraron perfiles duplicados.[/yellow]")
        return

    if not apply:
        tabla = Table(title="Perfiles duplicados")
        tabla.add_column("Perfil A")
        tabla.add_column("Perfil B")
        tabla.add_column("Acción")
        for grupo in grupos:
            for secundaria in grupo.secundarias:
                accion = (
                    f"Mantener {grupo.primaria.name} · "
                    f"Borrar {secundaria.name}"
                )
                tabla.add_row(
                    escape(grupo.primaria.name),
                    escape(secundaria.name),
                    escape(accion),
                )
        rich.print(tabla)
        rich.print(
            "\n[yellow]Para aplicar las fusiones:[/yellow] "
            "oc merge-profiles --apply"
        )
        raise typer.Exit(code=1)

    fusiones = 0
    eliminados = 0
    for grupo in grupos:
        fusionado = fusionar_perfiles(grupo)
        fusionado.primaria.write_text(fusionado.contenido, encoding="utf-8")
        for secundaria in fusionado.secundarias:
            secundaria.unlink()
        fusiones += 1
        eliminados += len(fusionado.secundarias)
        nombres = ", ".join(
            escape(secundaria.name) for secundaria in fusionado.secundarias
        )
        rich.print(
            f"[green]Perfil conservado:[/green] {escape(fusionado.primaria.name)} "
            f"· [red]Eliminados:[/red] {nombres}"
        )

    rich.print(
        f"Fusiones aplicadas: {fusiones} · Archivos eliminados: {eliminados}"
    )


@app.command("enrich-profiles")
@_manejar_errores
def enrich_profiles(
    apply: bool = typer.Option(
        False,
        "--apply",
        help="Escribir las referencias actualizadas (dry-run por defecto)",
    ),
) -> None:
    """Actualiza las referencias de los perfiles desde el corpus de documentos."""
    from core.generation.enrichment import (
        aplicar_referencias_con_cambios,
        contar_referencias,
    )
    from core.generation.profile_merger import _leer_perfil

    if not Path(META).is_dir():
        raise FileNotFoundError(
            "No se encontró '_meta/'. Ejecuta 'oc init' primero."
        )

    perfiles_dir = Path(META) / "perfiles"
    rutas_perfil = (
        sorted(perfiles_dir.glob("*.md")) if perfiles_dir.is_dir() else []
    )
    if not rutas_perfil:
        rich.print(
            "[yellow]No se encontraron perfiles en '_meta/perfiles/'.[/yellow]"
        )
        return

    documentos: List[Any] = []
    for archivo in _documentos_del_proyecto():
        try:
            doc = DocumentoMetadata.desde_markdown(
                archivo.read_text(encoding="utf-8")
            )
        except (ValueError, ValidationError) as exc:
            detalle = " ".join(str(exc).split())
            rich.print(
                f"[yellow]Omitido:[/yellow] {escape(str(archivo))} ({detalle})"
            )
        else:
            documentos.append((doc, archivo))

    cambios: List[tuple] = []
    for ruta in rutas_perfil:
        try:
            perfil = _leer_perfil(ruta)
            texto = ruta.read_text(encoding="utf-8")
        except (OSError, ValueError, yaml.YAMLError):
            rich.print(
                f"[yellow]⚠️ No se pudo leer {escape(ruta.name)} "
                "(perfil omitido).[/yellow]"
            )
            continue
        referencias = contar_referencias(
            perfil.entidad, perfil.variantes, documentos
        )
        resultado = aplicar_referencias_con_cambios(
            texto, referencias, perfiles_dir
        )
        if resultado.anadidas or resultado.actualizadas:
            cambios.append((ruta, perfil.entidad, resultado))

    if not cambios:
        rich.print(
            "[yellow]No hay referencias por añadir o actualizar.[/yellow]"
        )
        return

    if not apply:
        for _, entidad, resultado in cambios:
            partes = []
            if resultado.anadidas == 1:
                partes.append("se añadiría 1 referencia")
            elif resultado.anadidas:
                partes.append(f"se añadirían {resultado.anadidas} referencias")
            if resultado.actualizadas == 1:
                partes.append("se actualizaría 1 referencia existente")
            elif resultado.actualizadas:
                partes.append(
                    f"se actualizarían {resultado.actualizadas} "
                    "referencias existentes"
                )
            rich.print(
                f"[yellow]Perfil {escape(entidad)}: "
                f"{' · '.join(partes)}[/yellow]"
            )
        rich.print(
            "\n[yellow]Para aplicar:[/yellow] oc enrich-profiles --apply"
        )
        raise typer.Exit(code=1)

    total_anadidas = 0
    total_actualizadas = 0
    for ruta, entidad, resultado in cambios:
        ruta.write_text(resultado.texto, encoding="utf-8")
        total_anadidas += resultado.anadidas
        total_actualizadas += resultado.actualizadas
        rich.print(
            f"[green]✓ Perfil {escape(entidad)}: "
            f"{resultado.anadidas} añadidas · "
            f"{resultado.actualizadas} actualizadas[/green]"
        )
    rich.print(
        f"Referencias actualizadas: {len(cambios)} perfiles · "
        f"{total_anadidas} añadidas · {total_actualizadas} actualizadas"
    )


@app.command("validate")
@_manejar_errores
def validate() -> None:
    """Valida todos los documentos Markdown de 00_inbox/ y 10_docs/."""
    from core.query import rutas_documentos

    archivos = rutas_documentos(Path.cwd())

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


@app.command("search")
@_manejar_errores
def search(
    consulta: str = typer.Argument(..., help="Texto a buscar en los documentos"),
    campo: str = typer.Option(
        "texto", "--campo", help="Campo: texto, tags, conceptos o autor"
    ),
    limite: int = typer.Option(20, "--limite", help="Máximo de filas a mostrar"),
) -> None:
    """Busca documentos con core.query y muestra los resultados."""
    if limite < 1:
        raise ValueError("--limite debe ser 1 o mayor.")

    resultados = buscar_documentos(Path.cwd(), consulta, campo=campo)

    tabla = Table(title="Resultados de búsqueda")
    tabla.add_column("id")
    tabla.add_column("titulo")
    tabla.add_column("snippet")
    for resultado in resultados[:limite]:
        tabla.add_row(
            escape(resultado.id),
            escape(resultado.titulo),
            escape(resultado.snippet),
        )
    rich.print(tabla)
    if not resultados:
        rich.print("(sin coincidencias)")
    rich.print(f"Coincidencias: [bold]{len(resultados)}[/bold]")


@app.command("note")
@_manejar_errores
def note(
    documento: Optional[str] = typer.Argument(
        None, help="Documento destino (id o nombre de archivo)"
    ),
    contenido: Optional[str] = typer.Argument(None, help="Texto de la nota"),
    archivo: Optional[Path] = typer.Option(
        None, "--file", help="Leer el contenido de la nota desde un archivo"
    ),
) -> None:
    """Añade una nota a un documento delegando en core.query."""
    if documento is None:
        documento = Prompt.ask("Documento:")
    if archivo is not None:
        contenido = archivo.read_text(encoding="utf-8")
    elif contenido is None:
        contenido = Prompt.ask("Nota:")
    añadir_nota(Path.cwd(), documento, contenido)
    rich.print(f"Nota añadida a {escape(documento)}")


@app.command("link")
@_manejar_errores
def link(
    origen: str = typer.Argument(..., help="Documento origen (id o nombre de archivo)"),
    destino: str = typer.Argument(..., help="Documento destino (id o nombre de archivo)"),
    tipo: str = typer.Option(
        ..., "--tipo", help="Tipo de relación (refuta, apoya, amplia, cita, ...)"
    ),
    nota: Optional[str] = typer.Option(
        None, "--nota", help="Anotación libre sobre la relación"
    ),
) -> None:
    """Crea una relación tipada explícita entre dos documentos."""
    if añadir_relacion(Path.cwd(), origen, destino, tipo, nota):
        rich.print(
            f"[green]✓ Relación {escape(tipo)} creada: "
            f"{escape(origen)} → {escape(destino)}[/green]"
        )
        return
    rich.print("[yellow]La relación ya existe[/yellow]")


@app.command("remove")
@_manejar_errores
def remove(
    documento: str = typer.Argument(..., help="ID o nombre de archivo del documento"),
    cascade: bool = typer.Option(
        False,
        "--cascade",
        help="Purga las relaciones y dependencias entrantes antes de borrar",
    ),
    yes: bool = typer.Option(False, "--yes", help="No pedir confirmación"),
) -> None:
    """Elimina un documento manteniendo la integridad del grafo."""
    base = Path.cwd()
    meta = leer_metadatos(base, documento)
    referencias = referencias_entrantes(base, meta.id)
    if referencias and not cascade:
        # Delega en el core su ValueError canónico (conteos + --cascade),
        # sin escribir nada y sin pedir confirmación antes de fallar.
        eliminar_documento(base, meta.id)
    if not yes and not typer.confirm(f"¿Eliminar '{meta.id}'?"):
        rich.print("[yellow]Cancelado.[/yellow] No se eliminó ningún archivo.")
        raise typer.Exit(code=0)
    resultado = eliminar_documento(base, meta.id, cascade=cascade)
    rich.print(
        f"[green]✓ Documento '{resultado.id_borrado}' eliminado; "
        f"{resultado.referencias_purgadas} referencias purgadas en "
        f"{resultado.documentos_afectados} documentos[/green]"
    )


def _avisar_sin_relaciones(umbral: float) -> None:
    rich.print(
        "[yellow]No se encontraron relaciones con confianza >= "
        f"{umbral}[/yellow]"
    )


def _leer_candidatos(ruta: Path) -> list[ParCandidato]:
    """Parse the candidates JSON written by ``oc detect-candidates``."""
    if not ruta.exists():
        raise FileNotFoundError(
            f"No existe '{ruta}'. Ejecuta 'oc detect-candidates' primero."
        )
    try:
        datos = json.loads(ruta.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise ValueError(f"Archivo de candidatos inválido: {exc}") from exc
    if not isinstance(datos, list):
        raise ValueError("Archivo de candidatos inválido: se esperaba una lista.")
    candidatos: list[ParCandidato] = []
    for elemento in datos:
        if not isinstance(elemento, dict):
            raise ValueError("Archivo de candidatos inválido: cada par debe ser un objeto.")
        try:
            origen = elemento["origen"]
            destino = elemento["destino"]
            señales = elemento["señales"]
        except KeyError as exc:
            raise ValueError(
                f"Archivo de candidatos inválido: falta la clave {exc.args[0]}."
            ) from exc
        if not all(isinstance(x, str) and x for x in (origen, destino)) or not isinstance(señales, dict):
            raise ValueError(
                "Archivo de candidatos inválido: origen/destino deben ser textos y señales un objeto."
            )
        candidatos.append(ParCandidato(origen=origen, destino=destino, señales=señales))
    return candidatos


@app.command("analyze-relations")
@_manejar_errores
def analyze_relations(
    min_confianza: float = typer.Option(
        0.7, "--min-confianza", help="Confianza mínima de las propuestas (0.0-1.0)"
    ),
    output: Optional[str] = typer.Option(
        None, "--output", help="Guardar las propuestas en un archivo JSON"
    ),
    candidates: bool = typer.Option(
        False, "--candidates", help="Analizar solo los pares de _meta/candidates.json"
    ),
    candidates_file: Optional[str] = typer.Option(
        None,
        "--candidates-file",
        help="Ruta personalizada del archivo de candidatos (implica --candidates)",
    ),
) -> None:
    """Propone relaciones tipadas entre documentos usando el LLM."""
    config = load_config()
    llm = crear_llm(config)

    candidatos = None
    progreso = None
    if candidates or candidates_file:
        ruta = Path(candidates_file) if candidates_file else Path(META) / "candidates.json"
        candidatos = _leer_candidatos(ruta)
        progreso = (
            lambda indice, total: rich.print(
                f"[cyan]Analizando candidato {indice}/{total}...[/cyan]"
            )
        )

    try:
        propuestas = analizar_relaciones(
            Path.cwd(), llm, min_confianza, candidatos=candidatos, progreso=progreso
        )
    except (OSError, ValueError):
        raise
    except Exception as exc:  # fallo del proveedor LLM
        raise ValueError(f"Fallo al analizar relaciones: {exc}") from exc

    if output:
        ruta = Path(output)
        ruta.write_text(
            json.dumps(
                [
                    {
                        "origen": propuesta.origen,
                        "destino": propuesta.destino,
                        "tipo": propuesta.tipo,
                        "justificacion": propuesta.justificacion,
                        "confianza": propuesta.confianza,
                    }
                    for propuesta in propuestas
                ],
                ensure_ascii=False,
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
        if not propuestas:
            _avisar_sin_relaciones(min_confianza)
        rich.print(f"[green]✓ Propuestas escritas en {escape(output)}[/green]")
        return

    if not propuestas:
        _avisar_sin_relaciones(min_confianza)
        return

    tabla = Table(title="Relaciones propuestas", box=None)
    tabla.add_column("Origen")
    tabla.add_column("Destino")
    tabla.add_column("Tipo")
    tabla.add_column("Confianza", justify="right")
    tabla.add_column("Justificación")
    for propuesta in propuestas:
        tabla.add_row(
            escape(propuesta.origen),
            escape(propuesta.destino),
            escape(propuesta.tipo),
            f"{propuesta.confianza:.2f}",
            escape(propuesta.justificacion),
        )
    rich.print(tabla)


OPCIONES_REVIEW_RELACIONES = {
    "a": "Aceptar",
    "p": "Guardar como propuesta",
    "r": "Rechazar",
    "s": "Salir",
}


def _leer_propuestas(ruta: Path) -> List[Dict[str, Any]]:
    """Parse the proposals JSON written by ``oc analyze-relations --output``."""
    if not ruta.exists():
        raise FileNotFoundError(f"No existe el archivo de propuestas: {ruta}")
    try:
        datos = json.loads(ruta.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise ValueError(f"Archivo de propuestas inválido: {exc}") from exc
    if not isinstance(datos, list):
        raise ValueError(
            "Archivo de propuestas inválido: se esperaba una lista."
        )
    campos_texto = ("origen", "destino", "tipo", "justificacion")
    for elemento in datos:
        if not isinstance(elemento, dict):
            raise ValueError(
                "Archivo de propuestas inválido: cada propuesta debe ser un objeto."
            )
        faltan = [
            campo
            for campo in (*campos_texto, "confianza")
            if campo not in elemento
        ]
        if faltan:
            raise ValueError(
                "Archivo de propuestas inválido: faltan las claves "
                + ", ".join(faltan)
                + "."
            )
        if not all(isinstance(elemento[campo], str) for campo in campos_texto):
            raise ValueError(
                "Archivo de propuestas inválido: origen, destino, tipo y "
                "justificación deben ser textos."
            )
        confianza = elemento["confianza"]
        if isinstance(confianza, bool) or not isinstance(
            confianza, (int, float)
        ):
            raise ValueError(
                "Archivo de propuestas inválido: confianza debe ser numérica."
            )
    return datos


def _mostrar_propuesta(
    propuesta: Dict[str, Any], indice: int, total: int
) -> None:
    contenido = Group(
        f"[bold]{escape(propuesta['origen'])} → "
        f"{escape(propuesta['destino'])}[/bold]",
        f"Tipo: {escape(propuesta['tipo'])}",
        f"Confianza: {propuesta['confianza']:.2f}",
        f"Justificación: {escape(propuesta['justificacion'])}",
    )
    rich.print(
        Panel(contenido, title=f"Propuesta {indice}/{total}", expand=False)
    )


@app.command("review-relations")
@_manejar_errores
def review_relations(
    ruta: Path = typer.Argument(
        Path("propuestas.json"),
        help="Archivo JSON de propuestas generado por analyze-relations",
    ),
) -> None:
    """Revisa propuestas de relaciones y las convierte en enlaces curados.

    Sin LLM ni config.yaml: acepta, guarda como propuesta o rechaza cada
    propuesta, registrando el origen "ia" y el estado que decida el curador.
    """
    base = Path.cwd()
    rutas_documentos(base)  # valida el proyecto (oc init) antes de leer el JSON
    propuestas = _leer_propuestas(ruta)
    if not propuestas:
        rich.print("[yellow]No hay propuestas que revisar[/yellow]")
        return

    total = len(propuestas)
    aceptadas = 0
    guardadas = 0
    rechazadas = 0
    existentes = 0
    for indice, propuesta in enumerate(propuestas, start=1):
        _mostrar_propuesta(propuesta, indice, total)
        for clave, etiqueta in OPCIONES_REVIEW_RELACIONES.items():
            rich.print(escape(f"[{clave}] {etiqueta}"))
        eleccion = Prompt.ask(
            "Opción",
            choices=list(OPCIONES_REVIEW_RELACIONES),
            show_choices=False,
        )
        if eleccion == "s":
            break
        if eleccion == "r":
            rechazadas += 1
            continue
        estado = "verificado" if eleccion == "a" else "propuesto"
        creada = añadir_relacion(
            base,
            propuesta["origen"],
            propuesta["destino"],
            propuesta["tipo"],
            propuesta["justificacion"],
            origen_relacion="ia",
            estado_relacion=estado,
        )
        if not creada:
            existentes += 1
            rich.print(
                "[yellow]La relación ya existe: "
                f"{escape(propuesta['origen'])} → "
                f"{escape(propuesta['destino'])} "
                f"({escape(propuesta['tipo'])}).[/yellow]"
            )
        elif eleccion == "a":
            aceptadas += 1
        else:
            guardadas += 1

    rich.print(
        "[green]✓ "
        f"{aceptadas} aceptadas, "
        f"{guardadas} guardadas como propuesta, "
        f"{rechazadas} rechazadas, "
        f"{existentes} ya existentes[/green]"
    )


@app.command("detect-candidates")
@_manejar_errores
def detect_candidates(
    output: Optional[str] = typer.Option(
        None, "--output", help="Ruta del archivo JSON de candidatos"
    ),
) -> None:
    """Detecta pares de documentos con señales de relación sin usar el LLM."""
    candidatos = detectar_candidatos(Path.cwd())
    if not candidatos:
        rich.print("[yellow]No se encontraron candidatos[/yellow]")
        return
    ruta = Path(output) if output else Path(META) / "candidates.json"
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(
        json.dumps(
            [asdict(candidato) for candidato in candidatos],
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    destino = output if output else f"{META}/candidates.json"
    rich.print(
        f"[green]✓ {len(candidatos)} candidatos detectados y guardados en "
        f"{escape(destino)}[/green]"
    )


def _tabla_conteo(
    titulo: str, valores: dict[str, int], columna: str, unidad: str = "Documentos"
) -> Table:
    tabla = Table(title=titulo, box=None)
    tabla.add_column(columna)
    tabla.add_column(unidad, justify="right")
    for valor, cantidad in sorted(valores.items()):
        tabla.add_row(escape(str(valor)), str(cantidad))
    return tabla


def _tabla_top(
    titulo: str | None, filas: tuple[tuple[str, int], ...], columna: str
) -> Table:
    tabla = Table(title=titulo, box=None)
    tabla.add_column(columna)
    tabla.add_column("Documentos", justify="right")
    for valor, cantidad in filas:
        tabla.add_row(escape(valor), str(cantidad))
    return tabla


def _panel_documentos(datos: Estadisticas) -> Panel:
    relaciones = (
        _tabla_conteo(
            "Por tipo de relación",
            datos.relaciones_por_tipo,
            "Tipo",
            unidad="Relaciones",
        )
        if datos.relaciones_por_tipo
        else None
    )
    criterios = (
        _tabla_conteo(
            "Por nivel de criterio",
            datos.criterios_por_nivel,
            "Nivel",
            unidad="Criterios",
        )
        if datos.criterios_por_nivel
        else None
    )
    confianza = (
        _tabla_conteo(
            "Por nivel de confianza",
            datos.vencidos_por_confianza,
            "Nivel",
            unidad="Vencidos",
        )
        if datos.vencidos_por_confianza
        else None
    )
    contenido = [
        f"Total: [bold]{datos.total}[/bold]",
        f"Notas totales: [bold]{datos.notas_totales}[/bold]",
        f"Relaciones totales: [bold]{datos.relaciones_totales}[/bold]",
        f"Criterios: [bold]{datos.criterios_totales}[/bold]",
        f"Vencidos: [bold]{datos.vencidos}[/bold]",
        _tabla_conteo("Por directorio", datos.por_directorio, "Directorio"),
        _tabla_conteo("Por estado", datos.por_estado, "Estado"),
        _tabla_conteo("Por tipo", datos.por_tipo, "Tipo"),
    ]
    if relaciones is not None:
        contenido.append(relaciones)
    if criterios is not None:
        contenido.append(criterios)
    if confianza is not None:
        contenido.append(confianza)
    return Panel(
        Group(*contenido),
        title="Documentos",
        expand=False,
    )


def _panel_autores(datos: Estadisticas) -> Panel:
    return Panel(
        _tabla_top(None, datos.autores, "Autor"),
        title="Autores",
        expand=False,
    )


def _panel_conceptos_tags(datos: Estadisticas) -> Panel:
    return Panel(
        Group(
            _tabla_top("Conceptos", datos.conceptos, "Concepto"),
            _tabla_top("Tags", datos.tags, "Tag"),
        ),
        title="Conceptos y tags",
        expand=False,
    )


def _panel_glosario_perfiles(datos: Estadisticas) -> Panel:
    lineas: List[str] = []
    if datos.glosario is not None:
        lineas.append(f"Términos: [bold]{datos.glosario.total_terminos}[/bold]")
        lineas.append(
            "Definiciones placeholder: "
            f"[bold]{datos.glosario.definiciones_placeholder}[/bold]"
        )
    lineas.append(f"Perfiles: [bold]{datos.perfiles}[/bold]")
    return Panel("\n".join(lineas), title="Glosario y perfiles", expand=False)


@app.command("stats")
@_manejar_errores
def stats() -> None:
    """Muestra métricas del proyecto sin leer config.yaml ni usar el LLM."""
    datos = estadisticas(Path.cwd())
    if datos.glosario is None:
        rich.print(
            "[yellow]Aviso: no existe '_meta/glosario.md'; "
            "se omite el bloque del glosario.[/yellow]"
        )
    rich.print(_panel_documentos(datos))
    rich.print(_panel_autores(datos))
    rich.print(_panel_conceptos_tags(datos))
    rich.print(_panel_glosario_perfiles(datos))


def _verificador_por_defecto() -> str:
    """Slug of ``config.yaml``'s ``curador`` when available, else ``manual``."""
    try:
        config = load_config()
    except (OSError, ValidationError, ValueError):
        return "manual"
    if not config.curador:
        return "manual"
    return slugificar(config.curador) or "manual"


@app.command("check-vigencia")
@_manejar_errores
def check_vigencia(
    dias: Optional[int] = typer.Option(
        None, "--dias", help="Días sin verificación para considerar vencido"
    ),
    caducados: bool = typer.Option(
        False, "--caducados", help="Listar solo documentos con caducidad vencida"
    ),
) -> None:
    """Lista documentos vencidos o caducados sin leer config.yaml ni usar el LLM."""
    base = Path.cwd()
    if caducados:
        pendientes = vigencia_caducada(base)
    else:
        pendientes = documentos_vencidos(
            base, dias_max=180 if dias is None else dias
        )
    if not pendientes:
        rich.print("[green]✓ No hay documentos vencidos[/green]")
        return
    tabla = Table()
    tabla.add_column("ID")
    tabla.add_column("Título")
    tabla.add_column("Días", justify="right")
    tabla.add_column("Confianza")
    tabla.add_column("Verificado por")
    for vencido in pendientes:
        dias_texto = (
            "-"
            if vencido.dias_desde_verificacion is None
            else str(vencido.dias_desde_verificacion)
        )
        tabla.add_row(
            escape(vencido.id),
            escape(vencido.titulo),
            dias_texto,
            escape(vencido.nivel_confianza or "-"),
            escape(vencido.verificado_por or "-"),
        )
    rich.print(tabla)
    rich.print(f"[yellow]Aviso: {len(pendientes)} documentos vencidos[/yellow]")


def _truncar_entidad_progreso(nombre: str, max_len: int) -> str:
    if len(nombre) <= max_len:
        return nombre
    if max_len <= 1:
        return nombre[:max_len]
    cut = nombre[: max_len - 1].rstrip()
    sp = cut.rfind(" ")
    # preservar límite de palabra si no queda demasiado corto
    if sp >= max(5, (max_len - 1) // 2):
        cut = cut[:sp].rstrip()
    return cut + "…"


def _formatear_progreso_verify(ev: Any, width: int) -> str:
    etapa = "Resolviendo" if getattr(ev, "etapa", "") == "resolviendo" else "Aplicando"
    x = getattr(ev, "x", 0)
    y = getattr(ev, "y", 0)
    entidad = str(getattr(ev, "entidad", ""))
    obras_k = getattr(ev, "obras_k", None)
    obras_n = getattr(ev, "obras_n", None)
    prefix = f"{etapa} {x}/{y}: "
    suffix_obras = f" (obras {obras_k}/{obras_n})" if obras_n is not None else ""
    tail = "..."
    fijo = len(prefix) + len(suffix_obras) + len(tail)
    disponible = max(10, width - fijo)
    entidad_txt = _truncar_entidad_progreso(entidad, disponible)
    return f"{prefix}{entidad_txt}{suffix_obras}{tail}"


def _crear_hook_progreso(
    stream: Any, *, is_tty: bool, width: int
) -> tuple[Callable[[Any], None], Callable[[], None]]:
    """Crea (hook, finalizar) para progreso de verify en stderr.

    - TTY: reemplaza en línea con `\\r` y limpia cola (`\\x1b[K`), sin newline por evento.
    - non-TTY: una línea plana por evento, sin `\\r` ni ANSI.
    - finalizar(): emite un newline final solo en TTY si hubo al menos un evento.
    """
    activo = {"valor": False}

    def _hook(ev: Any) -> None:
        linea = _formatear_progreso_verify(ev, width)
        if is_tty:
            stream.write("\r" + linea + "\x1b[K")
            stream.flush()
        else:
            stream.write(linea + "\n")
            stream.flush()
        activo["valor"] = True

    def _finalizar() -> None:
        if is_tty and activo["valor"]:
            stream.write("\n")
            stream.flush()
            activo["valor"] = False

    return _hook, _finalizar


@app.command("verify")
@_manejar_errores
def verify(
    documento: Optional[str] = typer.Argument(
        None,
        help="Documento (id, nombre de archivo o ruta) para verificación de vigencia",
    ),
    fuente: Optional[str] = typer.Option(
        None, "--fuente", help="URL o referencia textual de la verificación (vigencia)"
    ),
    confianza: str = typer.Option(
        "medio", "--confianza", help="Nivel de confianza: alto, medio o bajo (vigencia)"
    ),
    caduca_en: Optional[str] = typer.Option(
        None, "--caduca-en", help="Fecha de caducidad (YYYY-MM-DD)"
    ),
    verificador: Optional[str] = typer.Option(
        None, "--verificador", help="Slug del verificador (default: curador)"
    ),
    apply: bool = typer.Option(
        False, "--apply", help="Persiste la verificación externa (Wikidata/Wikipedia/Wikiquote)"
    ),
    refresh: bool = typer.Option(
        False, "--refresh", help="Ignora caché y fuerza re-verificación externa"
    ),
    entity: Optional[str] = typer.Option(
        None, "--entity", help="Limita la verificación externa a esta entidad"
    ),
    lang: str = typer.Option(
        "es", "--lang", help="Idioma de verificación externa (solo 'es' soportado)"
    ),
    quiet: bool = typer.Option(
        False, "--quiet", help="Suprime progreso y avisos (conserva tabla y estado final)"
    ),
) -> None:
    """Verifica documentos (vigencia) o enriquece drafts/perfiles con fuentes externas.

    Sin DOCUMENTO: verifica externamente borradores/perfiles (_meta/queue_drafts, _meta/perfiles).
    Con DOCUMENTO: marca vigencia del documento (por id, stem o ruta a un documento gestionado).

    En modo externo el progreso por archivo se emite en stderr (TTY: reemplazo en línea;
    non-TTY: una línea por evento, sin ANSI). `--quiet` suprime progreso y avisos.
    """
    # Modo verificación externa (Wikidata/Wikipedia/Wikiquote) cuando no hay documento posicional
    # o cuando se usan flags propios de verificación externa.
    externo_flags = apply or refresh or entity is not None or lang != "es"
    # Compat: "oc verify <doc>" sin flags externos => vigencia (comportamiento original)
    if documento is not None and not externo_flags:
        # ¿parece un documento existente? delegar a vigencia
        caducidad: Optional[datetime] = None
        if caduca_en is not None:
            try:
                dia = datetime.strptime(caduca_en, "%Y-%m-%d").date()
            except ValueError:
                raise ValueError(
                    f"'{caduca_en}' no es una fecha válida (formato YYYY-MM-DD)"
                ) from None
            caducidad = datetime(
                dia.year, dia.month, dia.day, 23, 59, 59, tzinfo=timezone.utc
            )
        nombre = verificador if verificador is not None else _verificador_por_defecto()
        actualizado = actualizar_vigencia(
            Path.cwd(),
            documento,
            fuente=fuente,
            confianza=confianza,
            caduca_en=caducidad,
            verificado_por=nombre,
        )
        rich.print(
            f"[green]✓ Documento '{escape(actualizado.id)}' verificado "
            f"(confianza: {actualizado.vigencia.nivel_confianza})[/green]"
        )
        return

    # --- verificación externa ---
    # Si se pasó un posicional junto con flags externos, interprétalo como --entity.
    if documento is not None and entity is None:
        entity = documento
    base = Path.cwd()
    if lang != "es":
        rich.print("[red]Error: solo se soporta --lang es en esta versión.[/red]")
        raise typer.Exit(2)
    if not (base / "00_inbox").is_dir() or not (base / "10_docs").is_dir():
        rich.print("[red]Error: proyecto no inicializado. Ejecuta `oc init` primero.[/red]")
        raise typer.Exit(2)

    from core.verification import verificar_terceros

    hook = None
    finalizar_progreso = lambda: None

    if not quiet:
        import shutil as _shutil

        err_stream = sys.stderr
        is_tty = bool(getattr(err_stream, "isatty", lambda: False)())
        width = _shutil.get_terminal_size((80, 20)).columns
        hook, finalizar_progreso = _crear_hook_progreso(err_stream, is_tty=is_tty, width=width)

    try:
        informe = verificar_terceros(
            base, aplicar=apply, refresh=refresh, entidad=entity, lang=lang, progress_hook=hook
        )
    finally:
        finalizar_progreso()

    if not informe.resultados:
        rich.print("[yellow]No se encontraron borradores ni perfiles para verificar.[/yellow]")
        raise typer.Exit(0)

    if not quiet:
        for aviso in informe.avisos:
            rich.print(f"[yellow]Aviso: {escape(str(aviso))}[/yellow]")

    tabla = Table()
    tabla.add_column("Entidad")
    tabla.add_column("Tipo")
    tabla.add_column("Estado")
    tabla.add_column("Q-id")
    tabla.add_column("Confianza")
    for r in informe.resultados:
        v = r.verificacion
        qid = (v.wikidata_qid if v and v.wikidata_qid else "-")
        conf = (v.confianza if v and v.confianza else (v.razon if v and v.razon else "-"))
        estado = "verificado" if (v and v.verificado) else "pendiente"
        tabla.add_row(escape(r.nombre), escape(r.tipo), estado, escape(str(qid)), escape(str(conf)))
    rich.print(tabla)

    if apply:
        escritos = sum(1 for r in informe.resultados if r.escrito)
        rich.print(f"[green]✓ Verificación aplicada: {escritos} archivo(s) actualizados.[/green]")
    else:
        rich.print("[yellow]Dry-run: no se escribió ningún archivo. Usa --apply para persistir.[/yellow]")
    raise typer.Exit(0)


OPCIONES_REVIEW = {
    "1": "Confirmar todas las marcadas con ✓",
    "2": "Asignar autor a una obra sin autor (?)",
    "3": "Corregir autor de todas las obras de este grupo",
    "4": "Saltar este autor",
    "5": "Salir del comando",
}


def _etiqueta_autor(obras: List[ObraResumen]) -> str:
    """Most frequent original author form; ties broken by first appearance."""
    formas = [obra.autor_original for obra in obras if obra.autor_original]
    if not formas:
        return AUTOR_DESCONOCIDO
    conteo: Dict[str, int] = {}
    for forma in formas:
        conteo[forma] = conteo.get(forma, 0) + 1
    maximo = max(conteo.values())
    return next(
        forma for forma in dict.fromkeys(formas) if conteo[forma] == maximo
    )


def _mostrar_obras(etiqueta: str, obras: List[ObraResumen]) -> None:
    lineas: List[str] = []
    for indice, obra in enumerate(obras, start=1):
        marca = "?" if obra.autor_original is None else "✓"
        lineas.append(
            f"{indice}. {marca} {escape(obra.titulo)} "
            f"[dim]({escape(obra.id)})[/dim]"
        )
    rich.print(
        Panel(
            "\n".join(lineas),
            title=f"Autor: {escape(etiqueta)} ({len(obras)} obras)",
            expand=False,
        )
    )


def _asignar_autor(ruta: Path, nuevo_autor: str) -> None:
    """Rewrite only the frontmatter ``autor`` field, preserving the body."""
    texto = ruta.read_text(encoding="utf-8")
    doc = DocumentoMetadata.desde_markdown(texto)
    actualizado = doc.model_copy(update={"autor": [nuevo_autor]})
    partes = texto.split("---", 2)
    cuerpo = partes[2].strip() if len(partes) >= 3 else ""
    nuevo_texto = actualizado.to_frontmatter()
    if cuerpo:
        nuevo_texto += f"\n{cuerpo}\n"
    ruta.write_text(nuevo_texto, encoding="utf-8")


def _revisar_grupo(base: Path, clave: str) -> str:
    """Interactive menu for one author group; returns the chosen action.

    The inventory is re-read on every paint, so assignments and corrections
    are reflected immediately. Option 3 rewrites every work of the group and
    repaints it; the other terminal options hand control back to the caller.
    """
    while True:
        obras = listar_obras_por_autor(base).get(clave)
        if not obras:
            return "vacio"
        _mostrar_obras(_etiqueta_autor(obras), obras)
        hay_desconocidas = any(
            obra.autor_original is None for obra in obras
        )
        hay_registradas = any(
            obra.autor_original is not None for obra in obras
        )
        opciones = ["1"]
        if hay_desconocidas:
            opciones.append("2")
        if hay_registradas:
            opciones.append("3")
        opciones.extend(["4", "5"])
        for opcion_clave in opciones:
            rich.print(
                escape(f"[{opcion_clave}] {OPCIONES_REVIEW[opcion_clave]}")
            )
        opcion = Prompt.ask("Opción", choices=opciones, show_choices=False)
        if opcion == "5":
            return "salido"
        if opcion == "1":
            return "confirmado"
        if opcion == "4":
            return "saltado"

        if opcion == "3":
            nuevo_autor = Prompt.ask("Nuevo autor:").strip()
            if not nuevo_autor:
                rich.print("[yellow]Asignación cancelada.[/yellow]")
                continue
            for obra in obras:
                _asignar_autor(obra.ruta, nuevo_autor)
            plural = (
                "obra actualizada"
                if len(obras) == 1
                else "obras actualizadas"
            )
            rich.print(f"[green]✓ {len(obras)} {plural}[/green]")
            continue

        numeros = [
            str(indice)
            for indice, obra in enumerate(obras, start=1)
            if obra.autor_original is None
        ]
        eleccion = Prompt.ask(
            "Número de obra", choices=numeros, show_choices=False
        )
        obra = obras[int(eleccion) - 1]
        nuevo_autor = Prompt.ask("Nuevo autor:").strip()
        if not nuevo_autor:
            rich.print("[yellow]Asignación cancelada.[/yellow]")
            continue
        _asignar_autor(obra.ruta, nuevo_autor)
        rich.print(
            f"[green]Autor asignado:[/green] {escape(obra.id)} → "
            f"{escape(nuevo_autor)}"
        )
        return "asignado"


def _filtrar_obras(
    grupos: Dict[str, List[ObraResumen]],
    autor: Optional[str],
    solo_desconocidos: bool,
) -> Dict[str, List[ObraResumen]]:
    resultado = dict(grupos)
    if solo_desconocidos:
        resultado = (
            {AUTOR_DESCONOCIDO: resultado[AUTOR_DESCONOCIDO]}
            if AUTOR_DESCONOCIDO in resultado
            else {}
        )
    if autor is not None:
        consulta = set(normalizar_autor(autor).split())
        if not consulta:
            return {}
        resultado = {
            clave: obras
            for clave, obras in resultado.items()
            if consulta <= set(clave.split())
        }
    return resultado


def _exportar_obras_csv(
    grupos: Dict[str, List[ObraResumen]], destino: Path
) -> int:
    filas = [
        (
            obra.autor_original or AUTOR_DESCONOCIDO,
            obra.titulo,
            obra.id,
            str(obra.ruta),
        )
        for obras in grupos.values()
        for obra in obras
    ]
    with destino.open("w", encoding="utf-8", newline="") as archivo:
        escritor = csv.writer(archivo)
        escritor.writerow(["autor", "título", "id", "ruta"])
        escritor.writerows(filas)
    return len(filas)


@app.command("review-works")
@_manejar_errores
def review_works(
    author: Optional[str] = typer.Option(
        None,
        "--author",
        help="Revisar solo un autor (insensible a tildes)",
    ),
    unknown_only: bool = typer.Option(
        False, "--unknown-only", help="Mostrar solo obras sin autor"
    ),
    dry_run: bool = typer.Option(
        False, "--dry-run", help="Mostrar las obras sin modificar archivos"
    ),
    export_csv: Optional[Path] = typer.Option(
        None, "--export-csv", help="Exportar las obras a un CSV"
    ),
) -> None:
    """Revisa las obras por autor, asigna autores y corrige registrados."""
    base = Path.cwd()
    grupos = _filtrar_obras(listar_obras_por_autor(base), author, unknown_only)
    if not grupos:
        rich.print("No hay obras para revisar.")
        return

    if export_csv is not None:
        exportadas = _exportar_obras_csv(grupos, export_csv)
        rich.print(
            f"[green]Exportadas {exportadas} obras a "
            f"{escape(str(export_csv))}[/green]"
        )
        return

    if dry_run:
        total = 0
        for obras in grupos.values():
            _mostrar_obras(_etiqueta_autor(obras), obras)
            total += len(obras)
        rich.print(
            f"[dim]--dry-run: {total} obras en {len(grupos)} autores. "
            "No se modificó ningún archivo.[/dim]"
        )
        return

    for clave in grupos:
        if _revisar_grupo(base, clave) == "salido":
            break


@app.command("rename")
@_manejar_errores
def rename(
    ruta: Path = typer.Argument(..., help="Archivo o directorio a normalizar"),
    todos: bool = typer.Option(
        False, "--all", help="Incluir todos los archivos, no solo PDFs"
    ),
    dry_run: bool = typer.Option(
        False, "--dry-run", help="Mostrar los cambios sin aplicarlos"
    ),
    yes: bool = typer.Option(False, "--yes", help="No pedir confirmación"),
) -> None:
    """Limpia nombres de archivo conservando tildes y mayúsculas.

    Elimina caracteres peligrosos, cambia espacios por guiones bajos y recorta
    '_'/'-' de los extremos. Un directorio procesa solo sus PDFs salvo --all.
    Los YAML nunca se tocan y las colisiones reciben un sufijo numérico.
    """
    if not ruta.exists():
        raise FileNotFoundError(f"No existe la ruta: {ruta}")

    archivos = seleccionar_archivos(ruta, todos)
    cambios = planificar(ruta, todos)
    if not cambios:
        rich.print("No hay archivos que renombrar.")
        raise typer.Exit(code=0)

    tabla = Table(title="Renombrar archivos")
    tabla.add_column("Antes", style="yellow")
    tabla.add_column("Después", style="green")
    for origen, destino in cambios:
        tabla.add_row(escape(origen.name), escape(destino.name))
    rich.print(tabla)

    sin_cambios = len(archivos) - len(cambios)
    if dry_run:
        rich.print(
            f"[dim]--dry-run: {len(cambios)} cambios pendientes · "
            f"Sin cambios: {sin_cambios}. No se modificó ningún archivo.[/dim]"
        )
        raise typer.Exit(code=0)

    if not yes and not typer.confirm(f"¿Renombrar {len(cambios)} archivos?"):
        rich.print("[yellow]Cancelado.[/yellow] No se renombró ningún archivo.")
        raise typer.Exit(code=0)

    for origen, destino in cambios:
        origen.rename(destino)
    rich.print(
        f"[green]Renombrados: {len(cambios)}[/green] · Sin cambios: {sin_cambios}"
    )


_MODELOS_RECOMENDADOS = ("qwen2.5", "llama3")
_BASES_URL = {
    "openrouter": "https://openrouter.ai/api/v1",
    "openai": "https://api.openai.com/v1",
}


def _modelos_ollama() -> List[str]:
    """Local model names from ``ollama list``; never raises."""
    try:
        resultado = subprocess.run(
            ["ollama", "list"],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return []

    if resultado.returncode != 0:
        return []

    modelos: List[str] = []
    for linea in resultado.stdout.splitlines()[1:]:
        partes = linea.split()
        if partes:
            modelos.append(partes[0])
    return modelos


def _modelo_recomendado(modelos: List[str]) -> str | None:
    for prefijo in _MODELOS_RECOMENDADOS:
        for modelo in modelos:
            if prefijo in modelo:
                return modelo
    return modelos[0] if modelos else None


@app.command("mcp")
@_manejar_errores
def mcp(
    ruta: Path = typer.Argument(
        Path("."),
        help="Ruta al proyecto OpenCurator (por defecto, directorio actual)",
    ),
) -> None:
    """Expone el proyecto como servidor MCP por stdio."""
    try:
        from mcp_server.server import run as run_mcp
    except ImportError:
        typer.echo(
            "Error: Falta el extra de MCP. Instala con pip install -e '.[mcp]'",
            err=True,
        )
        raise typer.Exit(code=2)

    base = ruta.resolve()
    if not base.is_dir():
        typer.echo(f"Error: No existe la ruta '{ruta}'.", err=True)
        raise typer.Exit(code=2)

    run_mcp(base)


@app.command("setup")
@_manejar_errores
def setup() -> None:
    """Genera config.yaml eligiendo el provider de LLM interactivamente."""
    destino = Path(CONFIG_FILENAME)
    if destino.exists() and not typer.confirm(
        "config.yaml ya existe. ¿Sobrescribirlo?", default=False
    ):
        rich.print("[yellow]Configuración cancelada.[/yellow]")
        raise typer.Exit(code=0)

    ollama_en_path = shutil.which("ollama") is not None
    modelos = _modelos_ollama() if ollama_en_path else []

    if ollama_en_path:
        rich.print("[green]✓[/green] Ollama detectado en el PATH.")
        if modelos:
            rich.print("  Modelos locales: " + ", ".join(modelos))
        usar_ollama = typer.confirm("¿Usar Ollama local?", default=True)
    else:
        rich.print(
            "[yellow]No se detectó Ollama en el PATH.[/yellow] "
            "Instálalo (https://ollama.com) o usa una API externa."
        )
        usar_ollama = typer.confirm(
            "¿Configurar Ollama de todas formas (p. ej. servidor remoto)?",
            default=False,
        )

    if usar_ollama:
        sugerido = _modelo_recomendado(modelos) or "qwen2.5:7b"
        modelo = typer.prompt("Modelo", default=sugerido)
        base_url = typer.prompt("URL de Ollama", default="http://localhost:11434")
        config = AppConfig(
            llm=LLMConfig(
                default_provider="ollama",
                providers={"ollama": ProviderConfig(model=modelo, base_url=base_url)},
            )
        )
    else:
        proveedor = typer.prompt(
            "Proveedor externo (openrouter/openai)", default="openrouter"
        ).strip().lower()
        if proveedor not in _BASES_URL:
            raise ValueError(
                f"Proveedor externo inválido: '{proveedor}'. "
                "Elige 'openrouter' u 'openai'."
            )
        modelo = typer.prompt("Modelo", default="gpt-4o-mini")
        base_url = typer.prompt("URL base", default=_BASES_URL[proveedor])
        api_key_env = typer.prompt(
            "Variable de entorno con la API key",
            default=f"{proveedor.upper()}_API_KEY",
        )
        config = AppConfig(
            llm=LLMConfig(
                default_provider=proveedor,
                providers={
                    proveedor: ProviderConfig(
                        model=modelo, base_url=base_url, api_key_env=api_key_env
                    )
                },
            )
        )

    destino.write_text(
        yaml.safe_dump(
            config.model_dump(mode="json"), sort_keys=False, allow_unicode=True
        ),
        encoding="utf-8",
    )
    provider = config.llm.providers[config.llm.default_provider]
    rich.print(
        f"[green]✓[/green] '{CONFIG_FILENAME}' guardado con provider "
        f"[bold]{config.llm.default_provider}[/bold] (modelo {provider.model})."
    )


@app.command("triage")
@_manejar_errores
def triage(
    directorio: str = typer.Argument(..., help="Directorio con archivos a clasificar"),
    apply: bool = typer.Option(
        False, "--apply", help="Mover los archivos a triage/<categoria>/ (dry-run por defecto)"
    ),
    min_pages: Optional[int] = typer.Option(
        None, "--min-pages", help="Mínimo de páginas para pasar el filtro (inclusivo)"
    ),
    max_pages: Optional[int] = typer.Option(
        None, "--max-pages", help="Máximo de páginas para pasar el filtro (inclusivo)"
    ),
) -> None:
    """Clasifica archivos PDF/MD/TXT con el LLM para revisión previa a la ingesta.

    Por defecto muestra una tabla propuesta sin mover nada; --apply crea
    triage/<categoria>/ y mueve los archivos. Los errores por archivo se
    reportan como Desconocido en triage/errores/ sin abortar el lote.
    Con --min-pages/--max-pages filtra por páginas antes del LLM.
    """
    import json as _json
    from datetime import datetime, timezone

    from core.classification.triage import (
        CATEGORIA_ERROR,
        clasificar_archivo,
        extraer_texto,
    )
    from core.page_filter import (
        DECISION_ACEPTADO,
        DECISION_DEMASIADO_CORTO,
        DECISION_DEMASIADO_LARGO,
        DECISION_DESCONOCIDO,
        evaluar_filtro_paginas,
        validar_limites_paginas,
    )

    base = Path(directorio)
    if not base.exists():
        raise FileNotFoundError(f"No existe el directorio '{directorio}'")
    if not base.is_dir():
        raise ValueError(f"'{directorio}' no es un directorio.")

    validar_limites_paginas(min_pages, max_pages)
    filtro_activo = min_pages is not None or max_pages is not None

    extensiones = {".pdf", ".md", ".txt"}
    archivos = sorted(
        ruta
        for ruta in base.iterdir()
        if ruta.is_file() and ruta.suffix.lower() in extensiones
    )
    ignorados = [
        ruta.name
        for ruta in sorted(base.iterdir())
        if ruta.is_file() and ruta.suffix.lower() not in extensiones
    ]

    # pase de filtro de páginas (determinista, antes del LLM)
    decisiones: dict[Path, object] = {}
    if filtro_activo:
        for ruta in archivos:
            decisiones[ruta] = evaluar_filtro_paginas(ruta, min_pages, max_pages)

    necesita_llm = (not filtro_activo) or any(
        getattr(decisiones[r], "decision") in (DECISION_ACEPTADO, DECISION_DESCONOCIDO)
        for r in archivos
    ) if archivos else (not filtro_activo)

    if not filtro_activo:
        # compatibilidad: config requerida como antes (incluso sin archivos)
        config = load_config()
        llm = crear_llm(config)
    elif necesita_llm:
        config = load_config()
        llm = crear_llm(config)
    else:
        llm = None

    if not archivos:
        rich.print("[yellow]No hay archivos para clasificar[/yellow]")
        if ignorados:
            rich.print(
                f"[yellow]Aviso: {len(ignorados)} archivos de otras extensiones ignorados[/yellow]"
            )
        return

    tabla = Table(title=f"Triage de {base.name}")
    tabla.add_column("Archivo", style="white")
    if filtro_activo:
        tabla.add_column("Páginas", style="white")
    tabla.add_column("Categoría propuesta", style="cyan")
    tabla.add_column("Destino", style="green")

    # clasificación (paso lento, solo los que llegan al LLM)
    resultados: list[dict] = []
    a_clasificar = [
        ruta for ruta in archivos
        if not filtro_activo or getattr(decisiones[ruta], "decision") in (DECISION_ACEPTADO, DECISION_DESCONOCIDO)
    ]

    clasificaciones: dict[Path, dict] = {}
    if a_clasificar and llm is not None:
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            MofNCompleteColumn(),
            console=rich.get_console(),
        ) as progreso:
            tarea = progreso.add_task("Clasificando", total=len(a_clasificar))
            for ruta in a_clasificar:
                progreso.update(tarea, description=f"Clasificando {ruta.name}")
                try:
                    texto = extraer_texto(ruta)
                    clasificacion = clasificar_archivo(texto, llm)
                    clasificaciones[ruta] = {
                        "categoria": clasificacion.categoria,
                        "confianza": clasificacion.confianza,
                        "error": None,
                    }
                except Exception as exc:
                    clasificaciones[ruta] = {
                        "categoria": CATEGORIA_ERROR,
                        "confianza": "baja",
                        "error": str(exc),
                    }
                progreso.advance(tarea)

    for ruta in archivos:
        nombre = ruta.name
        decision = decisiones.get(ruta)
        if filtro_activo and decision is not None and decision.decision in (DECISION_DEMASIADO_CORTO, DECISION_DEMASIADO_LARGO):
            resultados.append({
                "ruta": ruta,
                "nombre": nombre,
                "paginas": decision.paginas,
                "categoria": "Rechazado (demasiado corto)" if decision.decision == DECISION_DEMASIADO_CORTO else "Rechazado (demasiado largo)",
                "confianza": "",
                "error": None,
                "rechazado_paginas": True,
                "motivo": decision.motivo,
                "desconocido_paginas": False,
            })
        else:
            info = clasificaciones.get(ruta, {
                "categoria": CATEGORIA_ERROR,
                "confianza": "baja",
                "error": "No se pudo clasificar (LLM no disponible).",
            })
            resultados.append({
                "ruta": ruta,
                "nombre": nombre,
                "paginas": getattr(decision, "paginas", None) if decision is not None else None,
                "categoria": info["categoria"],
                "confianza": info["confianza"],
                "error": info["error"],
                "rechazado_paginas": False,
                "motivo": None,
                "desconocido_paginas": filtro_activo and decision is not None and decision.decision == DECISION_DESCONOCIDO,
            })

    errores = 0
    clasificados = 0
    rechazados_cortos = 0
    rechazados_largos = 0
    desconocidos_paginas = 0
    aceptados_paginas = 0
    movimientos_pendientes = 0

    for r in resultados:
        nombre = r["nombre"]
        categoria = r["categoria"]
        confianza = r["confianza"]
        es_error = r["error"] is not None
        rechazado = r["rechazado_paginas"]
        desconocido = r["desconocido_paginas"]

        if rechazado:
            carpeta = "_rejected"
            if r["motivo"] == "rechazado_demasiado_corto":
                rechazados_cortos += 1
            else:
                rechazados_largos += 1
        elif es_error:
            errores += 1
            carpeta = "errores"
        else:
            carpeta = categoria
            if filtro_activo:
                aceptados_paginas += 1

        if desconocido:
            desconocidos_paginas += 1

        destino_dir = base / "triage" / carpeta
        destino = destino_dir / nombre
        destino_mostrado = str(Path("triage") / carpeta)

        if rechazado:
            cat_celda = f"[yellow]{escape(categoria)}[/yellow]"
        elif confianza == "baja" and not es_error:
            cat_celda = f"[yellow]{escape(categoria)} ⚠️ baja[/yellow]"
        elif es_error:
            cat_celda = f"[yellow]{escape(categoria)}[/yellow]"
        else:
            cat_celda = escape(categoria)

        estado_destino = destino_mostrado
        movido = False
        if apply:
            if destino.exists():
                estado_destino = "[yellow]⚠️ Destino existe[/yellow]"
            else:
                destino_dir.mkdir(parents=True, exist_ok=True)
                r["ruta"].rename(destino)
                movido = True
                if rechazado:
                    # log JSONL solo en movimiento exitoso de rechazo
                    log_dir = base / "_meta"
                    log_dir.mkdir(parents=True, exist_ok=True)
                    entrada = {
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                        "archivo": nombre,
                        "paginas": r["paginas"],
                        "motivo": r["motivo"],
                        "min_pages": min_pages,
                        "max_pages": max_pages,
                        "destino": str(Path("triage") / "_rejected" / nombre),
                    }
                    with (log_dir / "triage_page_filter.jsonl").open("a", encoding="utf-8") as fh:
                        fh.write(_json.dumps(entrada, ensure_ascii=False) + "\n")
                elif not es_error:
                    clasificados += 1
        else:
            movimientos_pendientes += 1
            if destino.exists():
                estado_destino = f"{destino_mostrado} [yellow](ya existe)[/yellow]"

        if filtro_activo:
            paginas_celda = "desconocido" if desconocido else str(r["paginas"])
            tabla.add_row(escape(nombre), paginas_celda, cat_celda, estado_destino)
        else:
            tabla.add_row(escape(nombre), cat_celda, estado_destino)

        if desconocido:
            rich.print(
                f"[yellow]Aviso: {escape(nombre)}: páginas desconocidas; se omite el filtro de páginas[/yellow]"
            )
        if rechazado:
            motivo_txt = "demasiado corto" if r["motivo"] == "rechazado_demasiado_corto" else "demasiado largo"
            rich.print(
                f"[yellow]Rechazado: {escape(nombre)} ({r['paginas']} páginas, {motivo_txt})[/yellow]"
            )
        if es_error:
            rich.print(f"[yellow]Aviso: {escape(nombre)}: {escape(str(r['error']))}[/yellow]")

    rich.print(tabla)

    if filtro_activo:
        rich.print(f"Aceptados por páginas: {aceptados_paginas}")
        rich.print(f"Rechazados por ser demasiado cortos: {rechazados_cortos}")
        rich.print(f"Rechazados por ser demasiado largos: {rechazados_largos}")
        rich.print(f"Páginas desconocidas (pasan con aviso): {desconocidos_paginas}")

    if ignorados:
        rich.print(
            f"[yellow]Aviso: {len(ignorados)} archivos de otras extensiones ignorados[/yellow]"
        )

    if not apply:
        if movimientos_pendientes:
            rich.print(
                f"[yellow]Para aplicar: oc triage {escape(directorio)} --apply[/yellow]"
            )
            raise typer.Exit(1)
        return

    rich.print(f"[green]✓ {clasificados} archivos clasificados[/green]")
    if errores:
        rich.print(
            f"[yellow]Aviso: {errores} archivos con errores en triage/errores/[/yellow]"
        )
        raise typer.Exit(1)

@app.command("discover")
@_manejar_errores
def discover(
    directorio: str = typer.Argument(..., help="Directorio con archivos Markdown a analizar"),
    apply: bool = typer.Option(
        False, "--apply", help="Inyectar entidades: en el frontmatter (dry-run por defecto)"
    ),
) -> None:
    """Descubre Autores/Obras/Conceptos en Markdown y propone perfiles (copiloto).

    Por defecto analiza y muestra una tabla + un script para copiar; nunca
    crea perfiles. Con --apply inyecta las entidades en el frontmatter
    preservando el cuerpo byte a byte.
    """
    from core.discovery import (
        descubrir_entidades,
        extraer_cuerpo,
        fusionar_entidades,
        inyectar_entidades,
    )
    from schemas.documento import DocumentoMetadata

    base = Path(directorio)
    if not base.exists():
        raise FileNotFoundError(f"No existe el directorio '{directorio}'")
    if not base.is_dir():
        raise ValueError(f"'{directorio}' no es un directorio.")

    config = load_config()
    llm = crear_llm(config)

    mds = sorted(ruta for ruta in base.iterdir() if ruta.is_file() and ruta.suffix.lower() == ".md")
    ignorados = [
        ruta.name
        for ruta in sorted(base.iterdir())
        if ruta.is_file() and ruta.suffix.lower() != ".md"
    ]

    if not mds:
        rich.print("[yellow]No hay archivos Markdown[/yellow]")
        if ignorados:
            rich.print(f"[yellow]Aviso: {len(ignorados)} archivos de otras extensiones ignorados[/yellow]")
        return

    tabla = Table(title=f"Discover: {base.name}")
    tabla.add_column("Archivo", style="white")
    tabla.add_column("Autores", style="cyan")
    tabla.add_column("Obras", style="magenta")
    tabla.add_column("Conceptos", style="green")

    resultados: list[dict] = []
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        MofNCompleteColumn(),
        console=rich.get_console(),
    ) as progreso:
        tarea = progreso.add_task("Descubriendo", total=len(mds))
        for ruta in mds:
            progreso.update(tarea, description=f"Analizando {ruta.name}")
            texto_archivo = ruta.read_text(encoding="utf-8")
            # validar frontmatter (sin LLM)
            try:
                doc = DocumentoMetadata.desde_markdown(texto_archivo)
            except Exception as exc:
                resultados.append({
                    "ruta": ruta,
                    "nombre": ruta.name,
                    "error": f"sin frontmatter válido ({exc})",
                    "entidades": None,
                    "entidades_existentes": [],
                    "skip_frontmatter": True,
                })
                progreso.advance(tarea)
                continue

            # texto para el LLM: cuerpo (sin frontmatter)
            cuerpo = extraer_cuerpo(texto_archivo).strip()
            if not cuerpo:
                # fallback a titulo/resumen
                cuerpo = (doc.titulo or "") + "\n" + (doc.resumen or "")
            try:
                entidades = descubrir_entidades(cuerpo, llm)
                resultados.append({
                    "ruta": ruta,
                    "nombre": ruta.name,
                    "error": None,
                    "entidades": entidades,
                    "entidades_existentes": list(doc.entidades),
                    "skip_frontmatter": False,
                })
            except Exception as exc:
                resultados.append({
                    "ruta": ruta,
                    "nombre": ruta.name,
                    "error": str(exc),
                    "entidades": None,
                    "entidades_existentes": list(doc.entidades),
                    "skip_frontmatter": False,
                })
            progreso.advance(tarea)

    errores = 0
    actualizados = 0
    pendientes = 0
    autores_todos: list[str] = []
    hay_entidades = False

    for r in resultados:
        nombre = r["nombre"]
        if r["error"]:
            if r["skip_frontmatter"]:
                rich.print(f"[yellow]Aviso: {escape(nombre)}: {escape(r['error'])}[/yellow]")
                tabla.add_row(escape(nombre), "[yellow](omitido)[/yellow]", "-", "-")
                continue
            errores += 1
            rich.print(f"[yellow]Aviso: {escape(nombre)}: {escape(str(r['error']))}[/yellow]")
            tabla.add_row(escape(nombre), "[yellow]⚠️ error[/yellow]", "-", "-")
            continue

        ent = r["entidades"]
        autores = list(ent.autores)
        obras = list(ent.obras)
        conceptos = list(ent.conceptos)
        autores_todos.extend(autores)
        todas = autores + obras + conceptos
        if todas:
            hay_entidades = True
        fusion = fusionar_entidades(r["entidades_existentes"], todas)
        if fusion != list(r["entidades_existentes"]):
            pendientes += 1

        tabla.add_row(
            escape(nombre),
            escape(", ".join(autores)) if autores else "-",
            escape(", ".join(obras)) if obras else "-",
            escape(", ".join(conceptos)) if conceptos else "-",
        )

        if apply:
            try:
                cambio = inyectar_entidades(r["ruta"], ent)
                if cambio:
                    actualizados += 1
            except Exception as exc:
                errores += 1
                rich.print(f"[yellow]Aviso: {escape(nombre)}: {escape(str(exc))}[/yellow]")

    rich.print(tabla)

    if ignorados:
        rich.print(f"[yellow]Aviso: {len(ignorados)} archivos de otras extensiones ignorados[/yellow]")

    # script propuesto (solo autores, dedup, orden estable)
    script_autores = fusionar_entidades([], autores_todos)
    if script_autores:
        rich.print("[yellow]Script propuesto (copiar y pegar):[/yellow]")
        for autor in script_autores:
            rich.print(f'oc generate profile --skip-existing "{escape(autor)}"')

    if not hay_entidades and errores == 0:
        rich.print("[yellow]No se detectaron entidades[/yellow]")
        return

    if not apply:
        if pendientes:
            rich.print(f"[yellow]Para aplicar: oc discover {escape(directorio)} --apply[/yellow]")
            raise typer.Exit(1)
        if errores:
            raise typer.Exit(1)
        if hay_entidades and pendientes == 0:
            rich.print("[yellow]Aviso: sin cambios[/yellow]")
            return
        return

    # apply
    if actualizados == 0 and errores == 0:
        rich.print("[yellow]Aviso: sin cambios[/yellow]")
        return

    rich.print(f"[green]✓ {actualizados} documentos actualizados[/green]")
    if errores:
        rich.print(f"[yellow]Aviso: {errores} archivos con errores[/yellow]")
        raise typer.Exit(1)


# --- Cola de intenciones (oc queue) ---
# Spec: openspec/changes/add-queue-command/specs/cli-layer/spec.md
# Spec: openspec/changes/add-queue-remove-clear/specs/cli-layer/spec.md


def _validar_proyecto_queue() -> None:
    if not Path(META).is_dir():
        raise FileNotFoundError(f"No se encontró '{META}/'. Ejecuta 'oc init' primero.")


def _tabla_queue(items: list, titulo: str, indices: Optional[list[int]] = None) -> Table:
    tabla = Table(title=titulo)
    tabla.add_column("#", style="dim")
    tabla.add_column("Tipo", style="cyan")
    tabla.add_column("Entidad", style="white")
    tabla.add_column("Estado", style="magenta")
    tabla.add_column("Contexto", style="dim")
    tabla.add_column("Resultado", style="green")
    numeros = indices if indices is not None else list(range(1, len(items) + 1))
    for numero, item in zip(numeros, items):
        resultado = (
            item.metas.get("borrador")
            or item.metas.get("candidatos")
            or item.metas.get("detalle")
            or "-"
        )
        tabla.add_row(
            str(numero),
            escape(item.tipo),
            escape(item.entidad),
            escape(item.estado),
            escape(item.contexto or "-"),
            escape(resultado),
        )
    return tabla


@queue_app.command("add")
@_manejar_errores
def queue_add(
    entidad: str = typer.Argument(..., help="Nombre de la entidad a añadir"),
    tipo: str = typer.Option("autor", "--tipo", help="autor | obra | concepto"),
    contexto: Optional[str] = typer.Option(None, "--contexto", help="Contexto del curador"),
    autor: Optional[str] = typer.Option(None, "--autor", help="Autor de la obra (solo --tipo obra)"),
) -> None:
    """Añade una entidad pendiente a _meta/queue.md."""
    from core.queue import añadir_item

    _validar_proyecto_queue()
    resultado = añadir_item(
        tipo=tipo, entidad=entidad, contexto=contexto, autor=autor
    )
    if resultado.duplicado:
        rich.print(f"[yellow]Aviso: ya existe en la cola: {escape(resultado.linea)}[/yellow]")
        return
    rich.print(f"[green]✓ Añadido a la cola:[/green] {escape(resultado.linea)}")


@queue_app.command("list")
@_manejar_errores
def queue_list() -> None:
    """Muestra los ítems de la cola con su estado y resultado."""
    from core.queue import leer_items

    _validar_proyecto_queue()
    items = leer_items()
    if not items:
        rich.print("[yellow]No hay items en la cola.[/yellow]")
        return
    rich.print(_tabla_queue(items, "Cola de intenciones"))


@queue_app.command("process")
@_manejar_errores
def queue_process(
    apply: bool = typer.Option(
        False, "--apply", help="Procesar pendientes con LLM (dry-run por defecto)"
    ),
    no_input: bool = typer.Option(
        False, "--no-input", help="No pedir entrada: ambigüedad → necesita_clarificación"
    ),
    no_compliance: bool = typer.Option(
        False, "--no-compliance", help="Omitir el comentario HTML de cumplimiento"
    ),
) -> None:
    """Procesa la cola (dry-run sin LLM/config; --apply genera borradores)."""
    from core.queue import leer_items, procesar_cola

    _validar_proyecto_queue()
    items = leer_items()
    pendientes = [item for item in items if item.estado == "pendiente"]

    if not apply:
        if not pendientes:
            rich.print("[yellow]No hay elementos pendientes en la cola.[/yellow]")
            return
        indices = [
            numero
            for numero, item in enumerate(items, 1)
            if item.estado == "pendiente"
        ]
        rich.print(_tabla_queue(pendientes, "Dry-run: pendientes en la cola", indices))
        rich.print("[yellow]Para aplicar: oc queue process --apply[/yellow]")
        raise typer.Exit(1)

    try:
        config = load_config()
    except FileNotFoundError as exc:
        raise ValueError(
            "No se encontró 'config.yaml'. Ejecuta 'oc setup' para configurar el LLM."
        ) from exc

    interactivo = sys.stdin.isatty() and not no_input

    def _elegir_candidato(entidad: str, candidatos: list[str]) -> Optional[str]:
        rich.print(f"[yellow]Ambigüedad para '{escape(entidad)}'. Candidatos:[/yellow]")
        for numero, candidato in enumerate(candidatos, 1):
            rich.print(f"  {numero}. {escape(candidato)}")
        respuesta = Prompt.ask(
            "Elige el número de candidato (o 's' para omitir)", default="s"
        ).strip()
        if respuesta.lower() in ("s", "skip", ""):
            return None
        try:
            indice = int(respuesta)
        except ValueError:
            return None
        return candidatos[indice - 1] if 1 <= indice <= len(candidatos) else None

    llm = crear_llm(config)
    resultado = procesar_cola(
        llm=llm,
        framework=config.compliance.framework,
        custom_notice=config.compliance.custom_notice,
        no_compliance=no_compliance,
        no_input=no_input,
        interactivo=interactivo,
        elegir_candidato=_elegir_candidato if interactivo else None,
    )
    if not resultado.items:
        rich.print("[yellow]No hay elementos pendientes en la cola.[/yellow]")
        return

    rich.print(_tabla_queue(leer_items(), "Cola de intenciones"))
    for item in resultado.items:
        if item.aviso:
            rich.print(f"[yellow]Aviso: {escape(item.aviso)}[/yellow]")
    if resultado.procesados:
        rich.print(f"[green]✓ {resultado.procesados} borrador(es) generados o vinculados[/green]")
    if resultado.ya_existe:
        rich.print(f"[yellow]Aviso: {resultado.ya_existe} entidad(es) ya existían[/yellow]")
    if resultado.clarificaciones:
        rich.print(
            f"[yellow]Aviso: {resultado.clarificaciones} requieren clarificación[/yellow]"
        )
    if resultado.errores:
        rich.print(
            f"[yellow]Aviso: {resultado.errores} elemento(s) con error "
            "(ver _meta/queue_drafts/errors/)[/yellow]"
        )
        raise typer.Exit(1)


@queue_app.command("remove")
@_manejar_errores
def queue_remove(
    indice: str = typer.Argument(..., help="Índice 1-based mostrado por 'oc queue list'"),
) -> None:
    """Elimina el ítem de la cola en el índice indicado."""
    from core.queue import eliminar_item

    _validar_proyecto_queue()
    try:
        numero = int(indice)
    except ValueError as exc:
        raise ValueError(
            f"Índice inválido: '{indice}'. Usa un número entero positivo."
        ) from exc
    item = eliminar_item(indice=numero)
    rich.print(
        f"[green]✓ Eliminado: {escape('[' + item.tipo + ']')} {escape(item.entidad)}[/green]"
    )


@queue_app.command("retype")
@_manejar_errores
def queue_retype(
    indice: str = typer.Argument(..., help="Índice 1-based mostrado por 'oc queue list'"),
    tipo: str = typer.Option(..., "--tipo", help="autor | obra | concepto"),
) -> None:
    """Cambia el tipo de un ítem de la cola (sin tocar drafts ni perfiles)."""
    from core.queue import TIPOS_COLA, cambiar_tipo

    _validar_proyecto_queue()
    if tipo not in TIPOS_COLA:
        raise ValueError(
            f"Tipo '{tipo}' inválido; valores permitidos: {', '.join(TIPOS_COLA)}"
        )
    try:
        numero = int(indice)
    except ValueError as exc:
        raise ValueError(
            f"Índice inválido: '{indice}'. Usa un número entero positivo."
        ) from exc

    resultado = cambiar_tipo(Path("."), indice=numero, nuevo_tipo=tipo)

    if resultado.tipo_anterior == resultado.tipo_nuevo and resultado.duplicado_linea is None:
        rich.print(f"[yellow]Aviso: el ítem ya es de tipo {escape(resultado.tipo_nuevo)}.[/yellow]")
        raise typer.Exit(0)

    if resultado.duplicado_linea is not None:
        rich.print(f"[yellow]Aviso: ya existe en la cola: {escape(resultado.duplicado_linea)}[/yellow]")
        raise typer.Exit(0)

    if resultado.estado == "procesado":
        rich.print("[yellow]Aviso: el ítem está procesado; el borrador existente no se regenera.[/yellow]")
    if resultado.meta_autor_eliminada:
        rich.print(
            f"[yellow]Aviso: se eliminó la meta 'autor: {escape(resultado.meta_autor_eliminada)}' (solo válida en ítems obra).[/yellow]"
        )
    if resultado.estado in ("necesita_clarificación", "error"):
        rich.print(
            f"[yellow]Aviso: El ítem conserva estado '{escape(resultado.estado)}' del tipo anterior; 'oc queue process' no lo re-evaluará hasta que se resetee a 'pendiente'.[/yellow]"
        )

    rich.print(
        f"[green]✓ Cambiado tipo: {escape('[' + resultado.tipo_anterior + ']')} {escape(resultado.entidad)} → {escape('[' + resultado.tipo_nuevo + ']')} {escape(resultado.entidad)}[/green]"
    )


@queue_app.command("clear")
@_manejar_errores
def queue_clear(
    todo: bool = typer.Option(False, "--all", help="Eliminar todos los ítems"),
    processed: bool = typer.Option(
        False, "--processed", help="Eliminar ítems procesado o ya_existe"
    ),
    errors: bool = typer.Option(False, "--errors", help="Eliminar ítems en error"),
    yes: bool = typer.Option(False, "--yes", help="Omitir confirmación de --all"),
) -> None:
    """Elimina ítems de la cola según el modo seleccionado."""
    from core.queue import leer_items, limpiar_cola

    _validar_proyecto_queue()
    modos = [("--all", todo), ("--processed", processed), ("--errors", errors)]
    activos = [nombre for nombre, activo in modos if activo]
    if len(activos) != 1:
        raise ValueError(
            "oc queue clear requiere un flag explícito.\n"
            "Opciones:\n"
            "  --all         Elimina todos los ítems de la cola\n"
            "  --processed   Elimina solo ítems procesados/ya_existe\n"
            "  --errors      Elimina solo ítems en estado error"
        )

    items = leer_items()
    if todo and not yes:
        pendientes = sum(1 for item in items if item.estado == "pendiente")
        if pendientes:
            if not sys.stdin.isatty():
                raise ValueError(
                    "Se requiere confirmación en modo no interactivo; "
                    "usa --yes para confirmar."
                )
            mensaje = (
                f"Se eliminarán {len(items)} ítems de la cola, "
                f"incluidos {pendientes} pendientes. ¿Continuar? (y/N)"
            )
            if not Confirm.ask(mensaje, default=False):
                rich.print("[yellow]Cancelado. No se modificó la cola.[/yellow]")
                return

    estados = (
        ("procesado", "ya_existe")
        if processed
        else ("error",)
        if errors
        else None
    )
    eliminados = limpiar_cola(estados=estados)
    if eliminados == 0:
        rich.print("[yellow]No hay items que eliminar.[/yellow]")
        return
    rich.print(f"[green]✓ {eliminados} ítem(s) eliminados[/green]")


# --- Escaneo de enlaces (oc scan) ---
# Spec: openspec/changes/add-scan-command/specs/cli-layer/spec.md


@app.command("scan")
@_manejar_errores
def scan(
    ruta: str = typer.Argument(..., help="Archivo .md o directorio a escanear"),
    tipo: str = typer.Option("autor", "--tipo", help="autor | obra | concepto"),
    apply: bool = typer.Option(False, "--apply", help="Añadir entidades nuevas a la cola"),
) -> None:
    """Escanea enlaces [[...]] y $...$ y propone entidades para la cola."""
    from core.queue import TIPOS_COLA, añadir_item
    from core.scan import planificar_escaneo, seleccionar_archivos

    _validar_proyecto_queue()
    if tipo not in TIPOS_COLA:
        raise ValueError(
            f"Tipo inválido '{tipo}'; valores permitidos: {', '.join(TIPOS_COLA)}"
        )

    objetivo = Path(ruta)
    if not objetivo.exists():
        raise FileNotFoundError(f"No existe la ruta: {ruta}")

    archivos = seleccionar_archivos(objetivo)
    if not archivos:
        rich.print("[yellow]No hay archivos Markdown[/yellow]")
        return

    resultado = planificar_escaneo(Path("."), archivos, tipo=tipo)

    for aviso in resultado.avisos:
        rich.print(f"[yellow]Aviso: {escape(aviso)}[/yellow]")

    tabla = Table(title=f"Scan: {escape(objetivo.name or ruta)}")
    tabla.add_column("Enlaces", style="white")
    tabla.add_column("Únicas", style="white")
    tabla.add_column("Ya curadas", style="cyan")
    tabla.add_column("Ya en cola", style="magenta")
    tabla.add_column("Nuevas", style="green")
    tabla.add_row(
        str(resultado.enlaces),
        str(resultado.unicas),
        str(resultado.curadas),
        str(resultado.en_cola),
        str(len(resultado.nuevas)),
    )
    rich.print(tabla)

    if resultado.enlaces == 0:
        rich.print("[yellow]No se detectaron enlaces[/yellow]")
        if resultado.archivos_fallidos:
            raise typer.Exit(1)
        return

    if not apply:
        if resultado.nuevas:
            for nombre in resultado.nuevas:
                rich.print(f"[dim]- {escape(nombre)}[/dim]")
            rich.print(
                f"[yellow]Para aplicar: oc scan {escape(ruta)} --apply[/yellow]"
            )
            raise typer.Exit(1)
        if resultado.archivos_fallidos:
            raise typer.Exit(1)
        rich.print("[yellow]Aviso: sin cambios[/yellow]")
        return

    añadidos = 0
    for nombre in resultado.nuevas:
        res = añadir_item(tipo=tipo, entidad=nombre)
        if not res.duplicado:
            añadidos += 1
    if añadidos == 0:
        rich.print("[yellow]Aviso: sin cambios[/yellow]")
    else:
        rich.print(f"[green]✓ {añadidos} ítem(s) añadidos a la cola[/green]")
    if resultado.archivos_fallidos:
        raise typer.Exit(1)


if __name__ == "__main__":
    app()
