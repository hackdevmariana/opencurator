"""CLI tests for ``oc generate quotes``.

Spec: openspec/changes/add-generate-quotes/specs/cli-layer/spec.md
"""

import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from cli.main import app
from core.ingestion.assembler import ensamblar_documento
from schemas.documento import DocumentoMetadata


class FakeLLM:
    """Answers book prompts and topic prompts with canned JSON."""

    def __init__(self, citas_libro=None, citas_tema=None, falla: bool = False):
        self.citas_libro = citas_libro or []
        self.citas_tema = citas_tema or []
        self.falla = falla
        self.prompts: list[str] = []

    def generar(self, prompt: str) -> str:
        self.prompts.append(prompt)
        if self.falla:
            raise RuntimeError("fallo simulado")
        if "Fragmento:" in prompt:
            return json.dumps(self.citas_libro)
        return json.dumps(self.citas_tema)


class FakeLLMCodeBlock(FakeLLM):
    """Wraps the topic answer in a Markdown code fence, as local models do."""

    def generar(self, prompt: str) -> str:
        respuesta = super().generar(prompt)
        return "```json\n" + respuesta + "\n```"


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
    cuerpo: str,
    autor: list[str] | None = None,
) -> Path:
    directorio.mkdir(parents=True, exist_ok=True)
    metadatos: dict = {
        "titulo": titulo,
        "tags": [],
        "conceptos": [],
        "resumen": "Resumen del documento.",
    }
    if autor is not None:
        metadatos["autor"] = autor
    doc = ensamblar_documento(
        cuerpo,
        metadatos,
        {
            "id": DocumentoMetadata.generar_id(titulo),
            "tipo": "pdf",
            "archivo_original": "origen.pdf",
        },
    )
    destino = directorio / f"{doc.id}.md"
    destino.write_text(doc.to_markdown(cuerpo), encoding="utf-8")
    return destino


CITA_LIBRO = (
    "La acción humana es el punto de partida de toda la economía y de todas "
    "las decisiones que tomamos cada día en el mercado libre"
)
CITA_TEMA = (
    "La libertad importa porque permite que cada persona persiga sus propios "
    "fines sin que otros le impongan por la fuerza un plan de vida ajeno"
)
CITA_NO_VERIFICABLE = (
    "frase que no aparece en el documento ni tampoco en ningún otro lugar de "
    "la base de conocimiento disponible para el curador"
)


@pytest.fixture
def base_de_conocimiento(runner):
    _init(runner)
    _escribir_doc(
        Path("00_inbox"),
        "La Acción Humana",
        f"{CITA_LIBRO} La libertad importa.",
        autor=["Ludwig von Mises"],
    )
    _escribir_doc(
        Path("10_docs"),
        "Socialismo",
        f"{CITA_TEMA} El socialismo falla.",
    )


def test_detecta_libro_automaticamente(runner, proyecto, monkeypatch, base_de_conocimiento):
    llm = FakeLLM(citas_libro=[CITA_LIBRO])
    _parchear_llm(monkeypatch, llm)

    resultado = runner.invoke(app, ["generate", "quotes", "acción humana"])

    assert resultado.exit_code == 0
    assert "Fragmento:" in llm.prompts[0]
    destino = proyecto / "_meta" / "citas" / "accion-humana.md"
    assert destino.exists()
    markdown = destino.read_text(encoding="utf-8")
    assert f"> {CITA_LIBRO}" in markdown
    assert "documento_origen: La Acción Humana" in markdown
    assert "citas verificadas guardadas en" in resultado.output


def test_consulta_sin_titulo_usa_modo_tema(runner, proyecto, monkeypatch, base_de_conocimiento):
    llm = FakeLLM(citas_tema=[{"texto": CITA_TEMA, "documento_id": "socialismo"}])
    _parchear_llm(monkeypatch, llm)

    resultado = runner.invoke(app, ["generate", "quotes", "libertad"])

    assert resultado.exit_code == 0
    assert "Fragmento:" not in llm.prompts[0]
    destino = proyecto / "_meta" / "citas" / "libertad.md"
    assert destino.exists()
    markdown = destino.read_text(encoding="utf-8")
    assert "tema: libertad" in markdown
    assert "documento_origen" not in markdown
    assert f"> {CITA_TEMA}" in markdown


def test_tema_acepta_respuesta_en_code_block(
    runner, proyecto, monkeypatch, base_de_conocimiento
):
    llm = FakeLLMCodeBlock(
        citas_tema=[{"texto": CITA_TEMA, "documento_id": "socialismo"}]
    )
    _parchear_llm(monkeypatch, llm)

    resultado = runner.invoke(app, ["generate", "quotes", "libertad"])

    assert resultado.exit_code == 0
    destino = proyecto / "_meta" / "citas" / "libertad.md"
    assert destino.exists()
    assert f"> {CITA_TEMA}" in destino.read_text(encoding="utf-8")


def test_topic_fuerza_modo_tema_aunque_coincida_un_titulo(
    runner, proyecto, monkeypatch, base_de_conocimiento
):
    llm = FakeLLM(
        citas_tema=[{"texto": CITA_LIBRO, "documento_id": "la-accion-humana"}]
    )
    _parchear_llm(monkeypatch, llm)

    resultado = runner.invoke(
        app, ["generate", "quotes", "La Acción Humana", "--topic"]
    )

    assert resultado.exit_code == 0
    assert "Fragmento:" not in llm.prompts[0]
    markdown = (proyecto / "_meta" / "citas" / "la-accion-humana.md").read_text(
        encoding="utf-8"
    )
    assert "documento_origen" not in markdown


def test_book_sin_coincidencia_falla_exit_2(runner, proyecto, monkeypatch, base_de_conocimiento):
    llm = FakeLLM(citas_libro=[CITA_LIBRO])
    _parchear_llm(monkeypatch, llm)

    resultado = runner.invoke(app, ["generate", "quotes", "zzz", "--book"])

    assert resultado.exit_code == 2
    assert "No existe el documento" in resultado.output
    assert not (proyecto / "_meta" / "citas").exists()
    assert llm.prompts == []


def test_book_y_topic_son_mutuamente_excluyentes(
    runner, proyecto, monkeypatch, base_de_conocimiento
):
    _parchear_llm(monkeypatch, FakeLLM(citas_libro=[CITA_LIBRO]))

    resultado = runner.invoke(
        app, ["generate", "quotes", "libertad", "--book", "--topic"]
    )

    assert resultado.exit_code == 2
    assert "mutuamente excluyentes" in resultado.output


def test_output_escribe_en_la_ruta_indicada(runner, proyecto, monkeypatch, base_de_conocimiento):
    llm = FakeLLM(citas_tema=[{"texto": CITA_TEMA, "documento_id": "socialismo"}])
    _parchear_llm(monkeypatch, llm)

    resultado = runner.invoke(
        app, ["generate", "quotes", "libertad", "--output", "notas/citas.md"]
    )

    assert resultado.exit_code == 0
    destino = proyecto / "notas" / "citas.md"
    assert destino.exists()
    assert "notas/citas.md" in resultado.output


def test_sin_citas_verificables_exit_0_sin_archivo(
    runner, proyecto, monkeypatch, base_de_conocimiento
):
    llm = FakeLLM(citas_libro=[CITA_NO_VERIFICABLE])
    _parchear_llm(monkeypatch, llm)

    resultado = runner.invoke(app, ["generate", "quotes", "La Acción Humana"])

    assert resultado.exit_code == 0
    assert "No se encontraron citas verificables" in resultado.output
    assert not (proyecto / "_meta" / "citas").exists()


def test_proyecto_no_inicializado_exit_2(runner, proyecto, monkeypatch):
    _parchear_llm(monkeypatch, FakeLLM())

    resultado = runner.invoke(app, ["generate", "quotes", "libertad"])

    assert resultado.exit_code == 2
    assert "oc init" in resultado.output


def test_fallo_del_llm_exit_2(runner, proyecto, monkeypatch, base_de_conocimiento):
    _parchear_llm(monkeypatch, FakeLLM(falla=True))

    resultado = runner.invoke(app, ["generate", "quotes", "La Acción Humana"])

    assert resultado.exit_code == 2
    assert "Fallo al extraer citas" in resultado.output
    assert not (proyecto / "_meta" / "citas").exists()
