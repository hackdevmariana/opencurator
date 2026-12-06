"""CLI tests for ``oc generate glossary``.

Spec: openspec/changes/add-generate-glossary/specs/cli-layer/spec.md
"""

from pathlib import Path

import pytest
from typer.testing import CliRunner

from cli.main import app
from core.ingestion.assembler import ensamblar_documento
from schemas.documento import DocumentoMetadata


class FakeLLM:
    """Returns a fixed definition; can fail for prompts containing a term."""

    def __init__(self, falla_en: str | None = None):
        self.falla_en = falla_en
        self.llamadas = 0

    def generar(self, prompt: str) -> str:
        self.llamadas += 1
        if self.falla_en and f'Término: "{self.falla_en}"' in prompt:
            raise RuntimeError("fallo simulado")
        return "Definición de prueba en dos frases. Segunda frase."


@pytest.fixture
def runner() -> CliRunner:
    return CliRunner()


@pytest.fixture(autouse=True)
def _columnas(monkeypatch):
    monkeypatch.setenv("COLUMNS", "200")


@pytest.fixture
def proyecto(tmp_path: Path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    return tmp_path


def _init(runner: CliRunner):
    return runner.invoke(app, ["init"])


def _parchear_llm(monkeypatch, llm: FakeLLM) -> None:
    monkeypatch.setattr("cli.main.crear_llm", lambda config: llm)


def _escribir_doc(
    directorio: Path,
    titulo: str,
    conceptos: list[str],
    cuerpo: str = "Cuerpo del documento.",
    resumen: str = "Resumen del documento.",
) -> Path:
    directorio.mkdir(parents=True, exist_ok=True)
    doc = ensamblar_documento(
        cuerpo,
        {"titulo": titulo, "tags": [], "conceptos": conceptos, "resumen": resumen},
        {
            "id": DocumentoMetadata.generar_id(titulo),
            "tipo": "pdf",
            "archivo_original": "origen.pdf",
        },
    )
    destino = directorio / f"{doc.id}.md"
    destino.write_text(doc.to_markdown(cuerpo), encoding="utf-8")
    return destino


def test_generate_glossary_writes_artifact(runner, proyecto, monkeypatch):
    _init(runner)
    _escribir_doc(
        proyecto / "00_inbox",
        "El Socialismo",
        ["socialismo", "calculo-economico"],
        cuerpo="El cálculo económico es central. Texto.",
    )
    _escribir_doc(proyecto / "10_docs", "Propiedad Privada", ["socialismo"])
    _parchear_llm(monkeypatch, FakeLLM())

    resultado = runner.invoke(app, ["generate", "glossary"])

    assert resultado.exit_code == 0
    glosario = proyecto / "_meta" / "glosario.md"
    assert glosario.exists()
    markdown = glosario.read_text(encoding="utf-8")
    assert markdown.startswith("# Glosario")
    assert "### socialismo" in markdown
    assert "### calculo-economico" in markdown
    assert "**Referencias:**" in markdown
    assert "(../00_inbox/" in markdown
    assert "Glosario: 2 términos · 2 documentos" in resultado.output


def test_generate_glossary_without_project_exits_2(runner, proyecto):
    resultado = runner.invoke(app, ["generate", "glossary"])

    assert resultado.exit_code == 2
    assert "init" in resultado.output
    assert "Traceback" not in resultado.output


def test_generate_glossary_without_documents_does_not_write(runner, proyecto):
    _init(runner)

    resultado = runner.invoke(app, ["generate", "glossary"])

    assert resultado.exit_code == 0
    assert "No hay documentos" in resultado.output
    assert not (proyecto / "_meta" / "glosario.md").exists()


def test_generate_glossary_omite_documentos_invalidos(runner, proyecto, monkeypatch):
    _init(runner)
    _escribir_doc(proyecto / "00_inbox", "Documento Válido", ["socialismo"])
    (proyecto / "00_inbox" / "roto.md").write_text("sin frontmatter", encoding="utf-8")
    _parchear_llm(monkeypatch, FakeLLM())

    resultado = runner.invoke(app, ["generate", "glossary"])

    assert resultado.exit_code == 0
    assert "Omitido" in resultado.output
    assert (proyecto / "_meta" / "glosario.md").exists()


def test_generate_glossary_fallo_parcial_exit_1(runner, proyecto, monkeypatch):
    _init(runner)
    _escribir_doc(proyecto / "00_inbox", "El Socialismo", ["socialismo"])
    _escribir_doc(proyecto / "10_docs", "Propiedad Privada", ["propiedad-privada"])
    llm = FakeLLM(falla_en="socialismo")
    _parchear_llm(monkeypatch, llm)

    resultado = runner.invoke(app, ["generate", "glossary"])

    assert resultado.exit_code == 1
    markdown = (proyecto / "_meta" / "glosario.md").read_text(encoding="utf-8")
    assert "_(definición no disponible)_" in markdown
    assert "Definiciones fallidas" in resultado.output
    assert llm.llamadas == 2  # una por término, sin abortar


def test_generate_glossary_regenera_sobrescribiendo(runner, proyecto, monkeypatch):
    _init(runner)
    _escribir_doc(proyecto / "00_inbox", "Documento Uno", ["socialismo"])
    _parchear_llm(monkeypatch, FakeLLM())
    runner.invoke(app, ["generate", "glossary"])
    (proyecto / "_meta" / "glosario.md").write_text("viejo", encoding="utf-8")

    resultado = runner.invoke(app, ["generate", "glossary"])

    assert resultado.exit_code == 0
    markdown = (proyecto / "_meta" / "glosario.md").read_text(encoding="utf-8")
    assert markdown.startswith("# Glosario")


class FallosLLM:
    """Fails for a set of terms; counts calls."""

    def __init__(self, fallos: set[str]):
        self.fallos = fallos
        self.llamadas = 0

    def generar(self, prompt: str) -> str:
        self.llamadas += 1
        if any(f'Término: "{fallo}"' in prompt for fallo in self.fallos):
            raise RuntimeError("fallo simulado")
        return "Definición de prueba en dos frases. Segunda frase."


def test_retry_failed_solo_regenera_placeholders(runner, proyecto, monkeypatch):
    _init(runner)
    _escribir_doc(
        proyecto / "00_inbox",
        "Documento A",
        conceptos=["socialismo", "calculo-economico", "propiedad-privada"],
    )
    _escribir_doc(proyecto / "10_docs", "Documento B", ["libre-mercado"])
    fallos = {"socialismo", "calculo-economico", "propiedad-privada"}
    _parchear_llm(monkeypatch, FallosLLM(fallos))

    primero = runner.invoke(app, ["generate", "glossary"])

    assert primero.exit_code == 1
    glosario = proyecto / "_meta" / "glosario.md"
    markdown = glosario.read_text(encoding="utf-8")
    assert markdown.count("_(definición no disponible)_") == 3
    markdown = markdown.replace(
        "Definición de prueba en dos frases. Segunda frase.",
        "Definición original preservada.",
        1,
    )
    glosario.write_text(markdown, encoding="utf-8")

    llm = FakeLLM()
    _parchear_llm(monkeypatch, llm)

    resultado = runner.invoke(app, ["generate", "glossary", "--retry-failed"])

    assert resultado.exit_code == 0
    assert llm.llamadas == 3
    markdown = glosario.read_text(encoding="utf-8")
    assert "_(definición no disponible)_" not in markdown
    assert "Definición original preservada." in markdown
    assert "Reintento: 3 de 3" in resultado.output


def test_retry_failed_sin_glosario_exit_2(runner, proyecto, monkeypatch):
    _init(runner)
    _escribir_doc(proyecto / "00_inbox", "Documento A", ["socialismo"])
    _parchear_llm(monkeypatch, FakeLLM())

    resultado = runner.invoke(app, ["generate", "glossary", "--retry-failed"])

    assert resultado.exit_code == 2
    assert "No existe" in resultado.output
    assert "oc generate glossary" in resultado.output
    assert "Traceback" not in resultado.output


def test_retry_failed_sin_fallidos_exit_0(runner, proyecto, monkeypatch):
    _init(runner)
    _escribir_doc(proyecto / "00_inbox", "Documento A", ["socialismo"])
    _parchear_llm(monkeypatch, FakeLLM())
    runner.invoke(app, ["generate", "glossary"])

    llm = FakeLLM()
    _parchear_llm(monkeypatch, llm)

    resultado = runner.invoke(app, ["generate", "glossary", "--retry-failed"])

    assert resultado.exit_code == 0
    assert llm.llamadas == 0
    assert "No hay términos fallidos" in resultado.output
