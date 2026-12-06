"""Tests for the OpenCurator CLI.

Spec: openspec/changes/add-cli-layer/specs/cli-layer/spec.md
"""

import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from cli.main import app
from core.ingestion.assembler import ensamblar_documento
from core.ingestion.converters import convertir_pdf
from schemas.documento import DocumentoMetadata

FIXTURE_PDF = Path(__file__).resolve().parents[1] / "fixtures" / "minimal.pdf"

METADATOS_IA = {
    "titulo": "La Escuela de Salamanca",
    "tags": ["historia"],
    "resumen": "Un resumen propuesto.",
    "conceptos": ["derecho-natural"],
}
HASH_IA = DocumentoMetadata.calcular_hash(json.dumps(METADATOS_IA))


class FakeLLM:
    """Stand-in for a provider: returns a fixed JSON completion or raises."""

    def __init__(self, respuesta=None, error=None):
        self._respuesta = respuesta
        self._error = error

    def generar(self, prompt: str) -> str:
        if self._error is not None:
            raise self._error
        if self._respuesta is not None:
            return self._respuesta
        return json.dumps(METADATOS_IA)


class FakeLLMPorTitulo:
    """Fake provider returning a different title on each call."""

    def __init__(self, titulos):
        self._titulos = list(titulos)
        self._i = 0

    def generar(self, prompt: str) -> str:
        titulo = self._titulos[min(self._i, len(self._titulos) - 1)]
        self._i += 1
        return json.dumps({**METADATOS_IA, "titulo": titulo})


@pytest.fixture
def runner() -> CliRunner:
    return CliRunner()


@pytest.fixture(autouse=True)
def _columnas(monkeypatch):
    # Keep Rich from wrapping the 71-character hash at 80 columns.
    monkeypatch.setenv("COLUMNS", "200")


@pytest.fixture
def proyecto(tmp_path: Path, monkeypatch) -> Path:
    monkeypatch.chdir(tmp_path)
    return tmp_path


def _parchear_llm(monkeypatch, llm: FakeLLM) -> None:
    monkeypatch.setattr("cli.main.crear_llm", lambda config: llm)


def _init(runner: CliRunner):
    return runner.invoke(app, ["init"])


def _documento(titulo: str = "Documento de prueba") -> DocumentoMetadata:
    return ensamblar_documento(
        "# Cuerpo del documento\n\nContenido.",
        {"titulo": titulo, "tags": [], "conceptos": []},
        {"id": "fuente-test-001", "tipo": "pdf", "archivo_original": "origen.pdf"},
    )


def _escribir(directorio: Path, doc: DocumentoMetadata, cuerpo: str = "# Cuerpo") -> Path:
    directorio.mkdir(parents=True, exist_ok=True)
    destino = directorio / f"{doc.id}.md"
    destino.write_text(doc.to_markdown(cuerpo), encoding="utf-8")
    return destino


# --- Ayuda ------------------------------------------------------------------


def test_help_lists_commands(runner):
    resultado = runner.invoke(app, ["--help"])
    assert resultado.exit_code == 0
    for comando in ("init", "ingest", "validate"):
        assert comando in resultado.output


def test_ingest_help_lists_pdf_and_url(runner):
    resultado = runner.invoke(app, ["ingest", "--help"])
    assert resultado.exit_code == 0
    assert "pdf" in resultado.output
    assert "url" in resultado.output


# --- init -------------------------------------------------------------------


def test_init_creates_structure_and_config(runner, proyecto):
    resultado = _init(runner)

    assert resultado.exit_code == 0
    for carpeta in ("00_inbox", "10_docs", "raw", "_meta"):
        assert (proyecto / carpeta).is_dir()
    config = proyecto / "config.yaml"
    assert config.is_file()
    contenido_config = config.read_text(encoding="utf-8")
    assert "default_provider: ollama" in contenido_config
    assert "providers:" in contenido_config
    assert "qwen2.5:7b" in contenido_config


def test_init_twice_fails_without_overwriting_config(runner, proyecto):
    _init(runner)
    config = proyecto / "config.yaml"
    config.write_text(config.read_text(encoding="utf-8") + "\n# modificado\n", encoding="utf-8")

    resultado = _init(runner)

    assert resultado.exit_code == 2
    assert "Error:" in resultado.output
    assert "# modificado" in config.read_text(encoding="utf-8")


# --- ingest pdf -------------------------------------------------------------


def test_ingest_pdf_writes_document_and_raw(runner, proyecto, monkeypatch):
    _init(runner)
    _parchear_llm(monkeypatch, FakeLLM())

    resultado = runner.invoke(app, ["ingest", "pdf", str(FIXTURE_PDF)])

    assert resultado.exit_code == 0
    documento = proyecto / "00_inbox" / "la-escuela-de-salamanca.md"
    assert documento.is_file()
    assert len(list((proyecto / "raw").glob("*.md"))) == 1
    # The saved frontmatter must validate through the schema reader.
    DocumentoMetadata.desde_markdown(documento.read_text(encoding="utf-8"))


def test_ingest_pdf_summary_shows_id_titulo_and_hash(runner, proyecto, monkeypatch):
    _init(runner)
    _parchear_llm(monkeypatch, FakeLLM())
    cuerpo, _ = convertir_pdf(str(FIXTURE_PDF))
    hash_esperado = DocumentoMetadata.calcular_hash(cuerpo)

    resultado = runner.invoke(app, ["ingest", "pdf", str(FIXTURE_PDF)])

    assert resultado.exit_code == 0
    assert "la-escuela-de-salamanca" in resultado.output
    assert "La Escuela de Salamanca" in resultado.output
    assert hash_esperado in resultado.output


def test_ingest_pdf_missing_file_exits_2_without_traceback(runner, proyecto):
    resultado = runner.invoke(app, ["ingest", "pdf", str(proyecto / "no-existe.pdf")])

    assert resultado.exit_code == 2
    assert "Error:" in resultado.output
    assert "Traceback" not in resultado.output


def test_ingest_pdf_overwrites_existing_same_id(runner, proyecto, monkeypatch):
    _init(runner)
    _parchear_llm(monkeypatch, FakeLLM())
    runner.invoke(app, ["ingest", "pdf", str(FIXTURE_PDF)])
    documento = proyecto / "00_inbox" / "la-escuela-de-salamanca.md"
    documento.write_text("MARCADOR ANTERIOR", encoding="utf-8")

    resultado = runner.invoke(app, ["ingest", "pdf", str(FIXTURE_PDF)])

    assert resultado.exit_code == 0
    contenido = documento.read_text(encoding="utf-8")
    assert "MARCADOR ANTERIOR" not in contenido
    assert contenido.startswith("---\n")


def test_ingest_pdf_invalid_llm_json_exits_2_without_traceback(runner, proyecto, monkeypatch):
    _init(runner)
    _parchear_llm(monkeypatch, FakeLLM(respuesta="esto no es JSON"))

    resultado = runner.invoke(app, ["ingest", "pdf", str(FIXTURE_PDF)])

    assert resultado.exit_code == 2
    assert "Error:" in resultado.output
    assert "Traceback" not in resultado.output


def test_ingest_pdf_without_config_asks_to_run_init(runner, proyecto, monkeypatch):
    _parchear_llm(monkeypatch, FakeLLM())

    resultado = runner.invoke(app, ["ingest", "pdf", str(FIXTURE_PDF)])

    assert resultado.exit_code == 2
    assert "init" in resultado.output


# --- ingest url -------------------------------------------------------------


def _parchear_extractor(monkeypatch, html="<html><body>contenido</body></html>"):
    monkeypatch.setattr(
        "core.ingestion.converters.trafilatura.fetch_url", lambda url: html
    )

    def _extract(descargado, url=None, output_format="markdown"):
        return "# Artículo\n\nContenido." if output_format == "markdown" else "texto crudo"

    monkeypatch.setattr("core.ingestion.converters.trafilatura.extract", _extract)


def test_ingest_url_writes_document(runner, proyecto, monkeypatch):
    _init(runner)
    _parchear_llm(monkeypatch, FakeLLM())
    _parchear_extractor(monkeypatch)

    resultado = runner.invoke(app, ["ingest", "url", "https://example.com/articulo"])

    assert resultado.exit_code == 0
    documento = proyecto / "00_inbox" / "la-escuela-de-salamanca.md"
    assert documento.is_file()
    assert "tipo: url" in documento.read_text(encoding="utf-8")


def test_ingest_url_download_failure_exits_2_without_traceback(runner, proyecto, monkeypatch):
    _init(runner)
    _parchear_llm(monkeypatch, FakeLLM())
    monkeypatch.setattr(
        "core.ingestion.converters.trafilatura.fetch_url", lambda url: None
    )

    resultado = runner.invoke(app, ["ingest", "url", "https://example.com/roto"])

    assert resultado.exit_code == 2
    assert "Error:" in resultado.output
    assert "Traceback" not in resultado.output


# --- validate ---------------------------------------------------------------


def test_validate_reports_valid_files(runner, proyecto):
    _init(runner)
    _escribir(proyecto / "00_inbox", _documento("Documento uno"))
    _escribir(proyecto / "10_docs", _documento("Documento dos"))

    resultado = runner.invoke(app, ["validate"])

    assert resultado.exit_code == 0
    assert "Válidos: 2" in resultado.output
    assert "Con errores: 0" in resultado.output


def test_validate_reports_invalid_file_and_exits_1(runner, proyecto):
    _init(runner)
    valido = _escribir(proyecto / "00_inbox", _documento("Documento válido"))
    invalido = proyecto / "10_docs" / "roto.md"
    invalido.parent.mkdir(parents=True, exist_ok=True)
    texto = _documento("Documento roto").to_markdown("# Cuerpo")
    invalido.write_text(
        texto.replace("---\n", "---\ncampo_desconocido: 1\n", 1), encoding="utf-8"
    )

    resultado = runner.invoke(app, ["validate"])

    assert resultado.exit_code == 1
    assert "roto.md" in resultado.output
    assert "campo_desconocido" in resultado.output
    assert "Válidos: 1" in resultado.output
    assert "Con errores: 1" in resultado.output
    assert valido.is_file()


def test_validate_without_project_exits_2(runner, proyecto):
    resultado = runner.invoke(app, ["validate"])

    assert resultado.exit_code == 2
    assert "init" in resultado.output
    assert "Traceback" not in resultado.output


def test_validate_empty_project_exits_0(runner, proyecto):
    _init(runner)

    resultado = runner.invoke(app, ["validate"])

    assert resultado.exit_code == 0
    assert "Válidos: 0" in resultado.output


# --- ingest pdf (lote) ------------------------------------------------------


def _copiar_pdfs(directorio: Path, *nombres: str) -> Path:
    directorio.mkdir(parents=True, exist_ok=True)
    for nombre in nombres:
        (directorio / nombre).write_bytes(FIXTURE_PDF.read_bytes())
    return directorio


def test_ingest_pdf_directory_processes_two_pdfs(runner, proyecto, monkeypatch):
    _init(runner)
    _parchear_llm(monkeypatch, FakeLLMPorTitulo(["Lote Alpha", "Lote Beta"]))
    lote = _copiar_pdfs(proyecto / "lote", "alpha.pdf", "beta.pdf")

    resultado = runner.invoke(app, ["ingest", "pdf", str(lote)])

    assert resultado.exit_code == 0
    documentos = sorted((proyecto / "00_inbox").glob("*.md"))
    assert [d.stem for d in documentos] == ["lote-alpha", "lote-beta"]
    assert "alpha.pdf" in resultado.output
    assert "beta.pdf" in resultado.output
    assert "Lote Alpha" in resultado.output
    assert "Lote Beta" in resultado.output
    assert "Ingeridos: 2" in resultado.output
    assert "Con errores: 0" in resultado.output


def test_ingest_pdf_empty_directory_exits_2(runner, proyecto, monkeypatch):
    _init(runner)
    _parchear_llm(monkeypatch, FakeLLM())
    (proyecto / "vacio").mkdir()

    resultado = runner.invoke(app, ["ingest", "pdf", str(proyecto / "vacio")])

    assert resultado.exit_code == 2
    assert "Error:" in resultado.output
    assert ".pdf" in resultado.output
    assert "Traceback" not in resultado.output


def test_ingest_pdf_directory_continues_after_failure(runner, proyecto, monkeypatch):
    _init(runner)
    _parchear_llm(monkeypatch, FakeLLMPorTitulo(["Lote Beta"]))
    lote = _copiar_pdfs(proyecto / "lote", "alpha.pdf", "beta.pdf")

    from core.ingestion.converters import convertir_pdf as convertir_pdf_real

    def _convertir(ruta: str):
        if Path(ruta).name == "alpha.pdf":
            raise ValueError("PDF corrupto: alpha.pdf")
        return convertir_pdf_real(ruta)

    monkeypatch.setattr("cli.main.convertir_pdf", _convertir)

    resultado = runner.invoke(app, ["ingest", "pdf", str(lote)])

    assert resultado.exit_code == 1
    assert "alpha.pdf" in resultado.output
    assert "PDF corrupto" in resultado.output
    assert "beta.pdf" in resultado.output
    assert "Ingeridos: 1" in resultado.output
    assert "Con errores: 1" in resultado.output
    documentos = sorted((proyecto / "00_inbox").glob("*.md"))
    assert [d.stem for d in documentos] == ["lote-beta"]


# --- ingest url (lote) ------------------------------------------------------


def test_ingest_url_txt_list_processes_urls(runner, proyecto, monkeypatch):
    _init(runner)
    _parchear_llm(monkeypatch, FakeLLMPorTitulo(["URL Uno", "URL Dos"]))
    _parchear_extractor(monkeypatch)
    lista = proyecto / "urls.txt"
    lista.write_text(
        "# comentario\n"
        "https://example.com/uno\n"
        "\n"
        "https://example.com/dos\n",
        encoding="utf-8",
    )

    resultado = runner.invoke(app, ["ingest", "url", str(lista)])

    assert resultado.exit_code == 0
    assert len(list((proyecto / "00_inbox").glob("*.md"))) == 2
    assert "https://example.com/uno" in resultado.output
    assert "https://example.com/dos" in resultado.output
    assert "Ingeridos: 2" in resultado.output


def test_ingest_url_txt_missing_file_exits_2(runner, proyecto, monkeypatch):
    _init(runner)
    _parchear_llm(monkeypatch, FakeLLM())

    resultado = runner.invoke(app, ["ingest", "url", str(proyecto / "no-existe.txt")])

    assert resultado.exit_code == 2
    assert "Error:" in resultado.output
    assert "Traceback" not in resultado.output


def test_ingest_url_directory_explains_txt_list(runner, proyecto, monkeypatch):
    _init(runner)
    _parchear_llm(monkeypatch, FakeLLM())
    (proyecto / "urls").mkdir()

    resultado = runner.invoke(app, ["ingest", "url", str(proyecto / "urls")])

    assert resultado.exit_code == 2
    assert ".txt" in resultado.output
    assert "Traceback" not in resultado.output


# --- generate ---------------------------------------------------------------


def test_help_lists_generate(runner):
    resultado = runner.invoke(app, ["--help"])

    assert resultado.exit_code == 0
    assert "generate" in resultado.output


def test_generate_glossary_without_concepts_exits_0(runner, proyecto):
    _init(runner)
    _escribir(proyecto / "00_inbox", _documento("Documento uno"))
    _escribir(proyecto / "10_docs", _documento("Documento dos"))

    resultado = runner.invoke(app, ["generate", "glossary"])

    assert resultado.exit_code == 0
    assert "no declaran conceptos" in resultado.output
    assert not (proyecto / "_meta" / "glosario.md").exists()


def test_generate_glossary_without_project_exits_2(runner, proyecto):
    resultado = runner.invoke(app, ["generate", "glossary"])

    assert resultado.exit_code == 2
    assert "init" in resultado.output
    assert "Traceback" not in resultado.output


def test_generate_profile_stub(runner, proyecto):
    _init(runner)

    resultado = runner.invoke(app, ["generate", "profile", "Universidad de Salamanca"])

    assert resultado.exit_code == 0
    assert "Universidad de Salamanca" in resultado.output
    assert "universidad-de-salamanca" in resultado.output
    assert "_meta/perfiles" in resultado.output


def test_generate_profile_requires_entity(runner, proyecto):
    _init(runner)

    resultado = runner.invoke(app, ["generate", "profile"])

    assert resultado.exit_code == 2
    assert "NOMBRE_ENTIDAD" in resultado.output.upper()


# --- salida limpia ----------------------------------------------------------


def test_cli_import_emits_no_urllib3_warning():
    import subprocess
    import sys

    raiz = Path(__file__).resolve().parents[2]
    resultado = subprocess.run(
        [sys.executable, "-W", "default", "-c", "import cli.main"],
        cwd=raiz,
        capture_output=True,
        text=True,
        timeout=60,
    )

    salida = resultado.stdout + resultado.stderr
    assert "SOCKS" not in salida
    assert "DependencyWarning" not in salida
