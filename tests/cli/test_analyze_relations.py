"""Tests for ``oc analyze-relations``.

Spec: openspec/changes/add-analyze-relations/specs/cli-layer/spec.md
"""

import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from cli.main import app
from core.ingestion.assembler import ensamblar_documento
from schemas.documento import DocumentoMetadata


class FakeLLM:
    """Returns a canned answer, recording the prompts."""

    def __init__(self, respuesta: str, falla: bool = False):
        self.respuesta = respuesta
        self.falla = falla
        self.prompts: list[str] = []

    def generar(self, prompt: str) -> str:
        self.prompts.append(prompt)
        if self.falla:
            raise RuntimeError("fallo simulado")
        return self.respuesta


@pytest.fixture
def runner() -> CliRunner:
    return CliRunner()


@pytest.fixture(autouse=True)
def _columnas(monkeypatch):
    monkeypatch.setenv("COLUMNS", "200")


@pytest.fixture
def proyecto(tmp_path: Path, monkeypatch) -> Path:
    monkeypatch.chdir(tmp_path)
    return tmp_path


def _init(runner: CliRunner):
    return runner.invoke(app, ["init"])


def _parchear_llm(monkeypatch, llm: FakeLLM) -> None:
    monkeypatch.setattr("cli.main.crear_llm", lambda config: llm)


def _escribir_doc(directorio: Path, titulo: str, doc_id: str) -> Path:
    doc = ensamblar_documento(
        "Cuerpo del documento.",
        {
            "titulo": titulo,
            "tags": [],
            "conceptos": [],
            "resumen": "Resumen del documento.",
        },
        {"id": DocumentoMetadata.generar_id(titulo), "tipo": "pdf", "archivo_original": "origen.pdf"},
    )
    doc.id = doc_id
    directorio.mkdir(parents=True, exist_ok=True)
    destino = directorio / f"{doc_id}.md"
    destino.write_text(doc.to_markdown("Cuerpo del documento."), encoding="utf-8")
    return destino


def _propuesta(confianza: float = 0.9) -> dict:
    return {
        "origen": "alfa",
        "destino": "beta",
        "tipo": "apoya",
        "justificacion": "Comparten la misma tesis central.",
        "confianza": confianza,
    }


def _dos_docs(proyecto: Path) -> None:
    _escribir_doc(proyecto / "00_inbox", "Alfa", "alfa")
    _escribir_doc(proyecto / "10_docs", "Beta", "beta")


def test_analyze_relations_muestra_tabla(runner, proyecto, monkeypatch):
    _init(runner)
    _dos_docs(proyecto)
    _parchear_llm(monkeypatch, FakeLLM(json.dumps([_propuesta()])))

    resultado = runner.invoke(app, ["analyze-relations"])

    assert resultado.exit_code == 0, resultado.output
    for columna in ("Origen", "Destino", "Tipo", "Confianza", "Justificación"):
        assert columna in resultado.output
    assert "alfa" in resultado.output
    assert "beta" in resultado.output
    assert "apoya" in resultado.output
    assert "0.90" in resultado.output
    assert "Comparten la misma tesis central." in resultado.output


def test_analyze_relations_output_escribe_json(runner, proyecto, monkeypatch):
    _init(runner)
    _dos_docs(proyecto)
    _parchear_llm(monkeypatch, FakeLLM(json.dumps([_propuesta()])))

    resultado = runner.invoke(
        app, ["analyze-relations", "--output", "propuestas.json"]
    )

    assert resultado.exit_code == 0, resultado.output
    assert "✓ Propuestas escritas en propuestas.json" in resultado.output
    assert "Justificación" not in resultado.output
    datos = json.loads((proyecto / "propuestas.json").read_text(encoding="utf-8"))
    assert datos == [
        {
            "origen": "alfa",
            "destino": "beta",
            "tipo": "apoya",
            "justificacion": "Comparten la misma tesis central.",
            "confianza": 0.9,
        }
    ]


def test_analyze_relations_sin_propuestas_avisa_en_amarillo(runner, proyecto, monkeypatch):
    _init(runner)
    _dos_docs(proyecto)
    _parchear_llm(monkeypatch, FakeLLM("[]"))

    resultado = runner.invoke(app, ["analyze-relations"])

    assert resultado.exit_code == 0, resultado.output
    assert "No se encontraron relaciones con confianza >= 0.7" in resultado.output


def test_analyze_relations_umbral_personalizado_se_interpola(runner, proyecto, monkeypatch):
    _init(runner)
    _dos_docs(proyecto)
    _parchear_llm(monkeypatch, FakeLLM(json.dumps([_propuesta(confianza=0.6)])))

    descartado = runner.invoke(
        app, ["analyze-relations", "--min-confianza", "0.9"]
    )
    aceptado = runner.invoke(
        app, ["analyze-relations", "--min-confianza", "0.5"]
    )

    assert descartado.exit_code == 0, descartado.output
    assert "No se encontraron relaciones con confianza >= 0.9" in descartado.output
    assert aceptado.exit_code == 0, aceptado.output
    assert "0.60" in aceptado.output


def test_analyze_relations_output_vacio_escribe_lista_vacia(runner, proyecto, monkeypatch):
    _init(runner)
    _dos_docs(proyecto)
    _parchear_llm(monkeypatch, FakeLLM("[]"))

    resultado = runner.invoke(
        app, ["analyze-relations", "--output", "propuestas.json"]
    )

    assert resultado.exit_code == 0, resultado.output
    assert "No se encontraron relaciones con confianza >= 0.7" in resultado.output
    assert "✓ Propuestas escritas en propuestas.json" in resultado.output
    assert json.loads((proyecto / "propuestas.json").read_text(encoding="utf-8")) == []


def test_analyze_relations_sin_proyecto_falla(runner, proyecto):
    resultado = runner.invoke(app, ["analyze-relations"])

    assert resultado.exit_code == 2
    assert "Error:" in resultado.output
    assert "oc init" in resultado.output


def test_analyze_relations_sin_config_falla(runner, proyecto):
    (proyecto / "00_inbox").mkdir()
    (proyecto / "10_docs").mkdir()

    resultado = runner.invoke(app, ["analyze-relations"])

    assert resultado.exit_code == 2
    assert "Error:" in resultado.output
    assert "config.yaml" in resultado.output


def test_analyze_relations_umbral_invalido_falla(runner, proyecto, monkeypatch):
    _init(runner)
    _dos_docs(proyecto)
    llm = FakeLLM("[]")
    _parchear_llm(monkeypatch, llm)

    resultado = runner.invoke(
        app, ["analyze-relations", "--min-confianza", "1.5"]
    )

    assert resultado.exit_code == 2
    assert "Error:" in resultado.output
    assert "min_confianza" in resultado.output
    assert llm.prompts == []


def test_analyze_relations_fallo_del_llm_falla(runner, proyecto, monkeypatch):
    _init(runner)
    _dos_docs(proyecto)
    _parchear_llm(monkeypatch, FakeLLM("[]", falla=True))

    resultado = runner.invoke(app, ["analyze-relations"])

    assert resultado.exit_code == 2
    assert "Fallo al analizar relaciones" in resultado.output


def test_analyze_relations_no_modifica_documentos(runner, proyecto, monkeypatch):
    _init(runner)
    ruta_alfa = _escribir_doc(proyecto / "00_inbox", "Alfa", "alfa")
    ruta_beta = _escribir_doc(proyecto / "10_docs", "Beta", "beta")
    antes_alfa = ruta_alfa.read_bytes()
    antes_beta = ruta_beta.read_bytes()
    _parchear_llm(monkeypatch, FakeLLM(json.dumps([_propuesta()])))

    resultado = runner.invoke(app, ["analyze-relations"])

    assert resultado.exit_code == 0, resultado.output
    assert ruta_alfa.read_bytes() == antes_alfa
    assert ruta_beta.read_bytes() == antes_beta


def _escribir_candidatos(proyecto: Path, ruta: str = "_meta/candidates.json"):
    destino = proyecto / ruta
    destino.parent.mkdir(parents=True, exist_ok=True)
    datos = [
        {
            "origen": "alfa",
            "destino": "beta",
            "señales": {"autor_compartido": ["Ana"], "conceptos_compartidos": ["estado"]},
        }
    ]
    destino.write_text(json.dumps(datos), encoding="utf-8")


def test_analyze_relations_candidates_lee_archivo_y_muestra_progreso(
    runner, proyecto, monkeypatch
):
    _init(runner)
    _dos_docs(proyecto)
    _escribir_candidatos(proyecto)
    llm = FakeLLM(json.dumps({"tipo": "apoya", "justificacion": "X.", "confianza": 0.9}))
    _parchear_llm(monkeypatch, llm)

    resultado = runner.invoke(app, ["analyze-relations", "--candidates"])

    assert resultado.exit_code == 0, resultado.output
    assert "Analizando candidato 1/1" in resultado.output
    assert len(llm.prompts) == 1
    assert "Documento A (alfa)" in llm.prompts[0]
    assert "autor_compartido: Ana" in llm.prompts[0]


def test_analyze_relations_candidates_file_implica_modo_candidato(
    runner, proyecto, monkeypatch
):
    _init(runner)
    _dos_docs(proyecto)
    _escribir_candidatos(proyecto, "otro.json")
    llm = FakeLLM(json.dumps({"tipo": "apoya", "justificacion": "X.", "confianza": 0.9}))
    _parchear_llm(monkeypatch, llm)

    resultado = runner.invoke(app, ["analyze-relations", "--candidates-file", "otro.json"])

    assert resultado.exit_code == 0, resultado.output
    assert "Analizando candidato 1/1" in resultado.output


def test_analyze_relations_candidates_archivo_faltante_falla(runner, proyecto, monkeypatch):
    _init(runner)
    _dos_docs(proyecto)
    _parchear_llm(monkeypatch, FakeLLM("[]"))

    resultado = runner.invoke(app, ["analyze-relations", "--candidates"])

    assert resultado.exit_code == 2
    assert "oc detect-candidates" in resultado.output
    assert "candidates.json" in resultado.output


def test_analyze_relations_candidates_archivo_invalido_falla(runner, proyecto, monkeypatch):
    _init(runner)
    _dos_docs(proyecto)
    (proyecto / "_meta" / "candidates.json").write_text("{no json", encoding="utf-8")
    _parchear_llm(monkeypatch, FakeLLM("[]"))

    resultado = runner.invoke(app, ["analyze-relations", "--candidates"])

    assert resultado.exit_code == 2
    assert "Error:" in resultado.output


def test_analyze_relations_candidates_vacio_no_llama_llm(runner, proyecto, monkeypatch):
    _init(runner)
    _dos_docs(proyecto)
    (proyecto / "_meta" / "candidates.json").write_text("[]", encoding="utf-8")
    llm = FakeLLM("[]")
    _parchear_llm(monkeypatch, llm)

    resultado = runner.invoke(app, ["analyze-relations", "--candidates"])

    assert resultado.exit_code == 0, resultado.output
    assert "No se encontraron relaciones con confianza >= 0.7" in resultado.output
    assert llm.prompts == []


def test_analyze_relations_candidates_con_output_escribe_json(
    runner, proyecto, monkeypatch
):
    _init(runner)
    _dos_docs(proyecto)
    _escribir_candidatos(proyecto)
    llm = FakeLLM(json.dumps({"tipo": "apoya", "justificacion": "X.", "confianza": 0.9}))
    _parchear_llm(monkeypatch, llm)

    resultado = runner.invoke(
        app, ["analyze-relations", "--candidates", "--output", "propuestas.json"]
    )

    assert resultado.exit_code == 0, resultado.output
    datos = json.loads((proyecto / "propuestas.json").read_text(encoding="utf-8"))
    assert len(datos) == 1
    assert datos[0]["origen"] == "alfa"
    assert datos[0]["destino"] == "beta"


def test_analyze_relations_candidates_muestra_progreso_multiple(
    runner, proyecto, monkeypatch
):
    _init(runner)
    _dos_docs(proyecto)
    destino = proyecto / "_meta" / "candidates.json"
    destino.write_text(
        json.dumps(
            [
                {"origen": "alfa", "destino": "beta", "señales": {"tags_compartidos": ["x"]}},
                {"origen": "alfa", "destino": "beta", "señales": {"conceptos_compartidos": ["y"]}},
            ]
        ),
        encoding="utf-8",
    )
    class Seq(FakeLLM):
        def __init__(self):
            self.prompts = []
            self.n = 0
        def generar(self, prompt):
            self.prompts.append(prompt)
            self.n += 1
            return json.dumps({"tipo": "apoya", "justificacion": "X.", "confianza": 0.9})
    llm = Seq()
    _parchear_llm(monkeypatch, llm)

    resultado = runner.invoke(app, ["analyze-relations", "--candidates"])

    assert resultado.exit_code == 0, resultado.output
    assert "Analizando candidato 1/2" in resultado.output
    assert "Analizando candidato 2/2" in resultado.output
    assert len(llm.prompts) == 2
