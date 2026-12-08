"""CLI tests for ``oc generate profile``.

Spec: openspec/changes/improve-profile-quality/specs/cli-layer/spec.md
"""

from pathlib import Path

import pytest
from typer.testing import CliRunner

from cli.main import app
from core.ingestion.assembler import ensamblar_documento
from schemas.documento import DocumentoMetadata


class FakeLLM:
    """Answers per profile section; can fail on a given section."""

    def __init__(self, falla_en: str | None = None):
        self.falla_en = falla_en
        self.llamadas = 0

    def generar(self, prompt: str) -> str:
        self.llamadas += 1
        if self.falla_en and self.falla_en in prompt:
            raise RuntimeError("fallo simulado")
        if "perfil rápido" in prompt:
            return (
                '{"resumen": "Economista austriaco. Liberal clásico.", '
                '"ideas": ["Libre mercado"], "obras": ["La acción humana"]}'
            )
        if "introducción de un perfil" in prompt:
            return "Economista austriaco. Defendió el liberalismo clásico."
        if "ideas clave" in prompt:
            return "- Defensa del libre mercado\n- Crítica al socialismo"
        return "- La acción humana\n- Socialismo"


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
    cuerpo: str = "Cuerpo del documento.",
    autor: list[str] | None = None,
    conceptos: list[str] | None = None,
) -> Path:
    directorio.mkdir(parents=True, exist_ok=True)
    metadatos: dict = {
        "titulo": titulo,
        "tags": [],
        "conceptos": conceptos or [],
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


def test_generate_profile_escribe_el_artefacto(runner, proyecto, monkeypatch):
    _init(runner)
    _escribir_doc(
        proyecto / "00_inbox",
        "La Acción Humana",
        cuerpo="Ludwig von Mises analiza la acción humana.",
        autor=["Ludwig von Mises"],
    )
    _escribir_doc(
        proyecto / "10_docs",
        "Socialismo",
        cuerpo="Ludwig von Mises criticó el socialismo.",
    )
    _parchear_llm(monkeypatch, FakeLLM())

    resultado = runner.invoke(app, ["generate", "profile", "Ludwig von Mises"])

    assert resultado.exit_code == 0
    destino = proyecto / "_meta" / "perfiles" / "ludwig-von-mises.md"
    assert destino.exists()
    markdown = destino.read_text(encoding="utf-8")
    assert markdown.startswith("---\n")
    assert "# Perfil: Ludwig von Mises" in markdown
    assert "## Resumen" in markdown
    assert "## Ideas clave / Contribuciones" in markdown
    assert "## Obras mencionadas" in markdown
    assert "## Referencias" in markdown
    assert "(../../00_inbox/" in markdown
    assert "(../../10_docs/" in markdown
    assert "Perfil: Ludwig von Mises" in resultado.output
    assert "menciones en 2 documentos" in resultado.output


def test_generate_profile_entidad_invalida_exit_2_sin_archivos(runner, proyecto, monkeypatch):
    _init(runner)
    monkeypatch.setattr(
        "cli.main.load_config",
        lambda: pytest.fail("no debe cargar config para una entidad inválida"),
    )
    monkeypatch.setattr(
        "cli.main.crear_llm",
        lambda config: pytest.fail("no debe crear LLM para una entidad inválida"),
    )

    resultado = runner.invoke(app, ["generate", "profile", "."])

    assert resultado.exit_code == 2
    assert "Nombre de entidad no válido" in resultado.output
    assert "." in resultado.output
    assert "Traceback" not in resultado.output
    assert not (proyecto / "_meta" / "perfiles").exists()


def test_generate_profile_entidad_valida_sigue_funcionando(runner, proyecto, monkeypatch):
    _init(runner)
    _escribir_doc(proyecto / "00_inbox", "Documento A", cuerpo="Mises escribió.")
    _parchear_llm(monkeypatch, FakeLLM())

    resultado = runner.invoke(app, ["generate", "profile", "Mises"])

    assert resultado.exit_code == 0, resultado.output
    assert (proyecto / "_meta" / "perfiles" / "mises.md").exists()


def test_generate_profile_entidad_ausente_exit_2(runner, proyecto, monkeypatch):
    _init(runner)
    _escribir_doc(proyecto / "00_inbox", "Documento A", cuerpo="Texto cualquiera.")
    llm = FakeLLM()
    _parchear_llm(monkeypatch, llm)

    resultado = runner.invoke(app, ["generate", "profile", "Entidad Inexistente"])

    assert resultado.exit_code == 2
    assert "No se encontró 'Entidad Inexistente'" in resultado.output
    assert "ortografía" in resultado.output
    assert "Traceback" not in resultado.output
    assert not (proyecto / "_meta" / "perfiles").exists()
    assert llm.llamadas == 0


def test_generate_profile_sin_proyecto_exit_2(runner, proyecto):
    resultado = runner.invoke(app, ["generate", "profile", "Mises"])

    assert resultado.exit_code == 2
    assert "init" in resultado.output
    assert "Traceback" not in resultado.output


def test_generate_profile_fallo_parcial_exit_1(runner, proyecto, monkeypatch):
    _init(runner)
    _escribir_doc(
        proyecto / "00_inbox",
        "Documento A",
        cuerpo="Mises escribió sobre economía.",
    )
    llm = FakeLLM(falla_en="ideas clave")
    _parchear_llm(monkeypatch, llm)

    resultado = runner.invoke(app, ["generate", "profile", "Mises"])

    assert resultado.exit_code == 1
    markdown = (
        proyecto / "_meta" / "perfiles" / "mises.md"
    ).read_text(encoding="utf-8")
    assert "_(no disponible)_" in markdown
    assert "Secciones fallidas" in resultado.output
    assert llm.llamadas == 3


def test_generate_profile_omite_documentos_invalidos(runner, proyecto, monkeypatch):
    _init(runner)
    _escribir_doc(proyecto / "00_inbox", "Documento A", cuerpo="Mises escribió.")
    (proyecto / "00_inbox" / "roto.md").write_text("sin frontmatter", encoding="utf-8")
    _parchear_llm(monkeypatch, FakeLLM())

    resultado = runner.invoke(app, ["generate", "profile", "Mises"])

    assert resultado.exit_code == 0
    assert "Omitido" in resultado.output
    assert (proyecto / "_meta" / "perfiles" / "mises.md").exists()


def test_generate_profile_quick_usa_una_sola_llamada(runner, proyecto, monkeypatch):
    _init(runner)
    _escribir_doc(proyecto / "00_inbox", "Documento A", cuerpo="Mises escribió.")
    llm = FakeLLM()
    _parchear_llm(monkeypatch, llm)

    resultado = runner.invoke(app, ["generate", "profile", "Mises", "--quick"])

    assert resultado.exit_code == 0
    assert llm.llamadas == 1
    destino = proyecto / "_meta" / "perfiles" / "mises.md"
    assert destino.exists()
    assert "origen: ia" in destino.read_text(encoding="utf-8")


def test_generate_profile_incluye_obras_de_metadatos(runner, proyecto, monkeypatch):
    _init(runner)
    _escribir_doc(
        proyecto / "00_inbox",
        "La Acción Humana",
        cuerpo="Murray N. Rothbard escribió sobre economía.",
        autor=["Murray N. Rothbard"],
    )
    _parchear_llm(monkeypatch, FakeLLM())

    resultado = runner.invoke(app, ["generate", "profile", "Murray N. Rothbard"])

    assert resultado.exit_code == 0
    markdown = (
        proyecto / "_meta" / "perfiles" / "murray-n-rothbard.md"
    ).read_text(encoding="utf-8")
    assert "origen: metadatos" in markdown
    assert "titulo: La Acción Humana" in markdown
