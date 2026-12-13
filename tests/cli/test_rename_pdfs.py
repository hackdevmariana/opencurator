"""Tests for ``oc rename-pdfs``.

Spec: openspec/changes/2026-12-12-add-rename-pdfs/specs/cli-layer/spec.md
"""

import json
from pathlib import Path

import pytest
import yaml
from typer.testing import CliRunner

import cli.main
from cli.main import app
from core.extraction import pdf_metadata
from schemas.documento import DocumentoMetadata

CONFIG = """version: "1.0"
llm:
  default_provider: ollama
  providers:
    ollama:
      enabled: true
      model: qwen2.5:7b
      base_url: http://localhost:11434
"""


class FakeLLM:
    """Canned replies keyed by a marker found in the prompt."""

    def __init__(
        self, respuestas: dict[str, str] | None = None, falla: bool = False
    ) -> None:
        self.respuestas = respuestas or {}
        self.falla = falla
        self.prompts: list[str] = []

    def generar(self, prompt: str) -> str:
        self.prompts.append(prompt)
        if self.falla:
            raise ValueError("Ollama no responde")
        for marca, respuesta in self.respuestas.items():
            if marca in prompt:
                return respuesta
        raise AssertionError(f"Prompt inesperado: {prompt[:120]}")


def _json(autor: str, titulo: str) -> str:
    return json.dumps({"autor": autor, "titulo": titulo})


@pytest.fixture
def runner() -> CliRunner:
    return CliRunner()


@pytest.fixture(autouse=True)
def _columnas(monkeypatch):
    monkeypatch.setenv("COLUMNS", "200")


@pytest.fixture
def directorio(tmp_path: Path, monkeypatch) -> Path:
    monkeypatch.chdir(tmp_path)
    (tmp_path / "config.yaml").write_text(CONFIG, encoding="utf-8")
    return tmp_path


@pytest.fixture
def textos(monkeypatch) -> dict[str, str]:
    """Patch the page reader: PDF contents come from this mapping."""
    contenido: dict[str, str] = {}
    monkeypatch.setattr(
        pdf_metadata,
        "_texto_paginas",
        lambda ruta, paginas=pdf_metadata.PAGINAS_LEIDAS: contenido.get(
            ruta.name, ""
        ),
    )
    return contenido


@pytest.fixture
def usar_llm(monkeypatch):
    def _usar(llm) -> None:
        monkeypatch.setattr(cli.main, "crear_llm", lambda config: llm)

    return _usar


def _pdf(directorio: Path, nombre: str) -> Path:
    ruta = directorio / nombre
    ruta.write_bytes(b"%PDF-1.4 contenido falso")
    return ruta


def _perfil(
    directorio: Path, entidad: str, variantes: list[str] | None = None
) -> Path:
    """Crea ``_meta/perfiles/<slug>.md`` con la entidad (y variantes opcionales)."""
    carpeta = directorio / "_meta" / "perfiles"
    carpeta.mkdir(parents=True, exist_ok=True)
    datos: dict = {"entidad": entidad}
    if variantes is not None:
        datos["variantes"] = variantes
    ruta = carpeta / f"{DocumentoMetadata.generar_id(entidad)}.md"
    ruta.write_text(
        "---\n"
        + yaml.safe_dump(datos, sort_keys=False, allow_unicode=True)
        + "---\n",
        encoding="utf-8",
    )
    return ruta


def test_dry_run_muestra_tabla_y_no_renombra(
    runner, directorio, textos, usar_llm
):
    _pdf(directorio, "12345.pdf")
    textos["12345.pdf"] = "inicio del libro"
    _perfil(directorio, "Gabriel García Márquez")
    usar_llm(FakeLLM({"inicio del libro": _json("Gabriel García Márquez", "Cien años de soledad")}))

    resultado = runner.invoke(app, ["rename-pdfs"])

    assert resultado.exit_code == 0, resultado.output
    assert "12345.pdf" in resultado.output
    assert "Gabriel_Garcia_Marquez__Cien_anos_de_soledad.pdf" in resultado.output
    assert "⏳ Pendiente" in resultado.output
    assert (directorio / "12345.pdf").exists()
    assert not (directorio / "Gabriel_Garcia_Marquez__Cien_anos_de_soledad.pdf").exists()


def test_apply_renombra_al_nombre_propuesto(runner, directorio, textos, usar_llm):
    _pdf(directorio, "12345.pdf")
    textos["12345.pdf"] = "inicio del libro"
    _perfil(directorio, "Gabriel García Márquez")
    usar_llm(FakeLLM({"inicio del libro": _json("Gabriel García Márquez", "Cien años de soledad")}))

    resultado = runner.invoke(app, ["rename-pdfs", "--apply"])

    assert resultado.exit_code == 0, resultado.output
    assert "✓ Renombrado" in resultado.output
    assert not (directorio / "12345.pdf").exists()
    renombrado = directorio / "Gabriel_Garcia_Marquez__Cien_anos_de_soledad.pdf"
    assert renombrado.exists()
    assert renombrado.read_bytes() == b"%PDF-1.4 contenido falso"


def test_ya_renombrado_muestra_sin_cambios(runner, directorio, textos, usar_llm):
    nombre = "Gabriel_Garcia_Marquez__Cien_anos_de_soledad.pdf"
    _pdf(directorio, nombre)
    textos[nombre] = "inicio del libro"
    _perfil(directorio, "Gabriel García Márquez")
    usar_llm(FakeLLM({"inicio del libro": _json("Gabriel García Márquez", "Cien años de soledad")}))

    resultado = runner.invoke(app, ["rename-pdfs", "--apply"])

    assert resultado.exit_code == 0, resultado.output
    assert "✓ Sin cambios" in resultado.output
    assert (directorio / nombre).exists()


def test_json_invalido_marca_revisar_manual_y_continua(
    runner, directorio, textos, usar_llm
):
    _pdf(directorio, "a.pdf")
    textos["a.pdf"] = "texto bueno"
    _pdf(directorio, "b.pdf")
    textos["b.pdf"] = "texto malo"
    _perfil(directorio, "Autor Bueno")
    usar_llm(
        FakeLLM(
            {
                "texto bueno": _json("Autor Bueno", "Título Bueno"),
                "texto malo": "No sé qué libro es.",
            }
        )
    )

    resultado = runner.invoke(app, ["rename-pdfs", "--apply"])

    assert resultado.exit_code == 0, resultado.output
    assert "⚠️ Revisar manualmente" in resultado.output
    assert (directorio / "b.pdf").exists()
    assert (directorio / "Autor_Bueno__Titulo_Bueno.pdf").exists()


def test_pdf_sin_texto_se_salta(runner, directorio, textos, usar_llm):
    _pdf(directorio, "escaneado.pdf")
    textos["escaneado.pdf"] = ""
    usar_llm(FakeLLM({}))

    resultado = runner.invoke(app, ["rename-pdfs", "--apply"])

    assert resultado.exit_code == 0, resultado.output
    assert "⚠️ Sin texto" in resultado.output
    assert (directorio / "escaneado.pdf").exists()


def test_destino_existente_no_se_sobrescribe(
    runner, directorio, textos, usar_llm
):
    _pdf(directorio, "origen.pdf")
    textos["origen.pdf"] = "texto"
    existente = directorio / "Autor__Titulo.pdf"
    existente.write_bytes(b"original")
    _perfil(directorio, "Autor")
    usar_llm(FakeLLM({"texto": _json("Autor", "Título")}))

    resultado = runner.invoke(app, ["rename-pdfs", "--apply"])

    assert resultado.exit_code == 0, resultado.output
    assert "⚠️ Destino existe" in resultado.output
    assert existente.read_bytes() == b"original"
    assert (directorio / "origen.pdf").exists()


def test_directorio_inexistente_exit_2(runner, directorio):
    resultado = runner.invoke(app, ["rename-pdfs", "no-existe"])

    assert resultado.exit_code == 2, resultado.output
    assert "Error:" in resultado.output
    assert "no-existe" in resultado.output


def test_sin_config_exit_2(runner, tmp_path, monkeypatch, textos):
    monkeypatch.chdir(tmp_path)
    _pdf(tmp_path, "a.pdf")
    textos["a.pdf"] = "texto"

    resultado = runner.invoke(app, ["rename-pdfs"])

    assert resultado.exit_code == 2, resultado.output
    assert "oc init" in resultado.output
    assert "oc setup" in resultado.output


def test_llm_caido_exit_2(runner, directorio, textos, usar_llm):
    _pdf(directorio, "a.pdf")
    textos["a.pdf"] = "texto"
    usar_llm(FakeLLM(falla=True))

    resultado = runner.invoke(app, ["rename-pdfs"])

    assert resultado.exit_code == 2, resultado.output
    assert "Error:" in resultado.output


def test_sin_pdfs_amarillo_exit_0(runner, directorio):
    resultado = runner.invoke(app, ["rename-pdfs"])

    assert resultado.exit_code == 0, resultado.output
    assert "No se encontraron archivos PDF" in resultado.output


def test_model_sobrescribe_el_de_la_config(
    runner, directorio, textos, monkeypatch
):
    _pdf(directorio, "a.pdf")
    textos["a.pdf"] = "texto"
    _perfil(directorio, "Autor")
    capturado: dict[str, str] = {}

    def _crear(config):
        capturado["model"] = config.llm.providers[
            config.llm.default_provider
        ].model
        return FakeLLM({"texto": _json("Autor", "Título")})

    monkeypatch.setattr(cli.main, "crear_llm", _crear)

    resultado = runner.invoke(app, ["rename-pdfs", "--model", "llama3.2"])

    assert resultado.exit_code == 0, resultado.output
    assert capturado["model"] == "llama3.2"


def test_archivos_en_orden_alfabetico(runner, directorio, textos, usar_llm):
    _pdf(directorio, "b.pdf")
    textos["b.pdf"] = "texto b"
    _pdf(directorio, "a.pdf")
    textos["a.pdf"] = "texto a"
    _perfil(directorio, "Autor A")
    _perfil(directorio, "Autor B")
    usar_llm(
        FakeLLM(
            {
                "texto a": _json("Autor A", "Título A"),
                "texto b": _json("Autor B", "Título B"),
            }
        )
    )

    resultado = runner.invoke(app, ["rename-pdfs"])

    assert resultado.exit_code == 0, resultado.output
    assert resultado.output.find("a.pdf") < resultado.output.find("b.pdf")


def test_apply_renombra_al_nombre_canonico(runner, directorio, textos, usar_llm):
    _pdf(directorio, "12345.pdf")
    textos["12345.pdf"] = "obra de schumpeter"
    _perfil(
        directorio,
        "Joseph Alois Schumpeter",
        variantes=["Joseph A. Schumpeter", "Joseph Schumpeter", "Schumpeter"],
    )
    usar_llm(
        FakeLLM(
            {
                "obra de schumpeter": _json(
                    "Joseph A. Schumpeter",
                    "Capitalismo, socialismo y democracia",
                )
            }
        )
    )

    resultado = runner.invoke(app, ["rename-pdfs", "--apply"])

    assert resultado.exit_code == 0, resultado.output
    assert "✓ Renombrado" in resultado.output
    esperado = (
        directorio
        / "Joseph_Alois_Schumpeter__Capitalismo,_socialismo_y_democracia.pdf"
    )
    assert esperado.exists()
    assert not (directorio / "12345.pdf").exists()


def test_autor_sin_perfil_muestra_estado_y_no_renombra(
    runner, directorio, textos, usar_llm
):
    _pdf(directorio, "a.pdf")
    textos["a.pdf"] = "texto a"
    _pdf(directorio, "b.pdf")
    textos["b.pdf"] = "texto b"
    _perfil(directorio, "Autor B")
    usar_llm(
        FakeLLM(
            {
                "texto a": _json("Desconocido", "Título A"),
                "texto b": _json("Autor B", "Título B"),
            }
        )
    )

    resultado = runner.invoke(app, ["rename-pdfs", "--apply"])

    assert resultado.exit_code == 0, resultado.output
    fila_a = next(
        linea for linea in resultado.output.splitlines() if "a.pdf" in linea
    )
    assert "⚠️ Autor no normalizado" in fila_a
    assert " - " in fila_a
    assert (directorio / "a.pdf").exists()
    assert "Desconocido__" not in resultado.output
    assert (directorio / "Autor_B__Titulo_B.pdf").exists()


def test_sin_directorio_de_perfiles_bloquea_todos(
    runner, directorio, textos, usar_llm
):
    _pdf(directorio, "a.pdf")
    textos["a.pdf"] = "texto"
    usar_llm(FakeLLM({"texto": _json("Autor", "Título")}))

    resultado = runner.invoke(app, ["rename-pdfs", "--apply"])

    assert resultado.exit_code == 0, resultado.output
    assert "⚠️ Autor no normalizado" in resultado.output
    assert (directorio / "a.pdf").exists()
    assert "1 autores no normalizados. Crea perfiles con:" in resultado.output
    assert '  oc generate profile "Nombre del autor"' in resultado.output


def test_resumen_cuenta_autores_no_normalizados(
    runner, directorio, textos, usar_llm
):
    _pdf(directorio, "a.pdf")
    textos["a.pdf"] = "texto a"
    _pdf(directorio, "b.pdf")
    textos["b.pdf"] = "texto b"
    usar_llm(
        FakeLLM(
            {
                "texto a": _json("Uno", "Título A"),
                "texto b": _json("Dos", "Título B"),
            }
        )
    )

    resultado = runner.invoke(app, ["rename-pdfs"])

    assert resultado.exit_code == 0, resultado.output
    assert "⚠️ 2 autores no normalizados. Crea perfiles con:" in resultado.output
    assert '  oc generate profile "Nombre del autor"' in resultado.output
