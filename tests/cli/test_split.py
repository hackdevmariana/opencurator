"""CLI tests for ``oc split``.

Spec: openspec/changes/add-split-command/specs/cli-layer/spec.md
"""

import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from cli.main import app
from core.ingestion.assembler import ensamblar_documento
from schemas.documento import DocumentoMetadata


class FakeLLM:
    """Picks the last candidate position, or fails, or echoes a canned reply."""

    def __init__(self, elige_ultimo: bool = False, falla: bool = False):
        self.elige_ultimo = elige_ultimo
        self.falla = falla
        self.prompts: list[str] = []

    def generar(self, prompt: str) -> str:
        self.prompts.append(prompt)
        if self.falla:
            raise RuntimeError("fallo simulado")
        if self.elige_ultimo:
            posiciones = []
            for linea in prompt.splitlines():
                cabecera = linea.split(":", 1)[0].strip()
                if cabecera.isdigit():
                    posiciones.append(int(cabecera))
            return json.dumps([posiciones[-1]])
        return "[]"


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


CUERPO_DOS_CAPITULOS = "Capítulo 1\nuno\nCapítulo 2\ndos\n"


def test_division_heuristica_crea_la_carpeta(runner, proyecto):
    _init(runner)
    _escribir_doc(Path("00_inbox"), "Libro", CUERPO_DOS_CAPITULOS)

    resultado = runner.invoke(app, ["split", "libro"])

    assert resultado.exit_code == 0
    carpeta = proyecto / "00_inbox" / "libro"
    assert (carpeta / "cap-01.md").exists()
    assert (carpeta / "cap-02.md").exists()
    assert "✓ 2 capítulos creados en" in resultado.output
    assert "00_inbox/libro" in resultado.output


def test_dry_run_no_escribe(runner, proyecto):
    _init(runner)
    _escribir_doc(Path("00_inbox"), "Libro", CUERPO_DOS_CAPITULOS)

    resultado = runner.invoke(app, ["split", "libro", "--dry-run"])

    assert resultado.exit_code == 0
    assert resultado.output.count("· ") == 2
    assert "Se detectaron 2 secciones" in resultado.output
    assert not (proyecto / "00_inbox" / "libro").exists()


def test_sin_secciones_exit_0_amarillo(runner, proyecto):
    _init(runner)
    _escribir_doc(Path("00_inbox"), "Libro", "Solo texto sin encabezados.\n")

    resultado = runner.invoke(app, ["split", "libro"])

    assert resultado.exit_code == 0
    assert "No se detectaron secciones" in resultado.output
    assert not (proyecto / "00_inbox" / "libro").exists()


def test_patron_personalizado(runner, proyecto):
    _init(runner)
    _escribir_doc(
        Path("00_inbox"), "Libro", "Libro 1\n## Sección\na\nLibro 2\nb\n"
    )

    resultado = runner.invoke(app, ["split", "libro", "--pattern", r"^Libro \d+"])

    assert resultado.exit_code == 0
    carpeta = proyecto / "00_inbox" / "libro"
    assert sorted(p.name for p in carpeta.glob("*.md")) == ["cap-01.md", "cap-02.md"]


def test_llm_usa_el_modelo(runner, proyecto, monkeypatch):
    _init(runner)
    _escribir_doc(Path("00_inbox"), "Libro", CUERPO_DOS_CAPITULOS)
    llm = FakeLLM(elige_ultimo=True)
    _parchear_llm(monkeypatch, llm)

    resultado = runner.invoke(app, ["split", "libro", "--llm"])

    assert resultado.exit_code == 0
    assert len(llm.prompts) == 1
    assert len(list((proyecto / "00_inbox" / "libro").glob("*.md"))) == 2


def test_output_escribe_en_la_ruta_indicada(runner, proyecto):
    _init(runner)
    _escribir_doc(Path("00_inbox"), "Libro", CUERPO_DOS_CAPITULOS)

    resultado = runner.invoke(app, ["split", "libro", "--output", "salida/libro"])

    assert resultado.exit_code == 0
    carpeta = proyecto / "salida" / "libro"
    assert (carpeta / "cap-01.md").exists()
    assert "salida/libro" in resultado.output


def test_patron_invalido_exit_2(runner, proyecto):
    _init(runner)
    _escribir_doc(Path("00_inbox"), "Libro", CUERPO_DOS_CAPITULOS)

    resultado = runner.invoke(app, ["split", "libro", "--pattern", "["])

    assert resultado.exit_code == 2
    assert "Patrón inválido" in resultado.output


def test_documento_inexistente_exit_2(runner, proyecto):
    _init(runner)

    resultado = runner.invoke(app, ["split", "no-existe"])

    assert resultado.exit_code == 2
    assert "No existe el documento" in resultado.output


def test_proyecto_no_inicializado_exit_2(runner, proyecto, monkeypatch):
    _parchear_llm(monkeypatch, FakeLLM())

    resultado = runner.invoke(app, ["split", "libro"])

    assert resultado.exit_code == 2
    assert "oc init" in resultado.output


def test_fallo_del_llm_exit_2(runner, proyecto, monkeypatch):
    _init(runner)
    _escribir_doc(Path("00_inbox"), "Libro", CUERPO_DOS_CAPITULOS)
    _parchear_llm(monkeypatch, FakeLLM(falla=True))

    resultado = runner.invoke(app, ["split", "libro", "--llm"])

    assert resultado.exit_code == 2
    assert "Fallo al dividir el documento" in resultado.output
    assert not (proyecto / "00_inbox" / "libro").exists()


# --- --from-index -----------------------------------------------------------

CUERPO_PLANO = (
    "Prefacio\nintro\n"
    "LA ACCIÓN HUMANA\nuno\n"
    "LA SOCIEDAD\ndos\n"
)


def test_from_index_divide_cuerpo_plano(runner, proyecto):
    _init(runner)
    _escribir_doc(Path("00_inbox"), "Libro", CUERPO_PLANO)
    Path("indice.txt").write_text(
        "# índice del libro\n\nLA ACCIÓN HUMANA\nLA SOCIEDAD\n", encoding="utf-8"
    )

    resultado = runner.invoke(app, ["split", "libro", "--from-index", "indice.txt"])

    assert resultado.exit_code == 0
    carpeta = proyecto / "00_inbox" / "libro"
    assert sorted(p.name for p in carpeta.glob("*.md")) == [
        "cap-01.md",
        "cap-02.md",
        "cap-03.md",
    ]
    assert "✓ 3 capítulos creados en" in resultado.output


def test_from_index_dry_run_no_escribe(runner, proyecto):
    _init(runner)
    _escribir_doc(Path("00_inbox"), "Libro", CUERPO_PLANO)
    Path("indice.txt").write_text("LA ACCIÓN HUMANA\nLA SOCIEDAD\n", encoding="utf-8")

    resultado = runner.invoke(
        app, ["split", "libro", "--from-index", "indice.txt", "--dry-run"]
    )

    assert resultado.exit_code == 0
    assert resultado.output.count("· ") == 2
    assert "Se detectaron 2 secciones" in resultado.output
    assert not (proyecto / "00_inbox" / "libro").exists()


def test_from_index_con_llm_exit_2(runner, proyecto):
    _init(runner)
    _escribir_doc(Path("00_inbox"), "Libro", CUERPO_PLANO)
    Path("indice.txt").write_text("LA ACCIÓN HUMANA\n", encoding="utf-8")

    resultado = runner.invoke(
        app, ["split", "libro", "--from-index", "indice.txt", "--llm"]
    )

    assert resultado.exit_code == 2
    assert "--from-index no puede combinarse con --llm ni --pattern" in resultado.output


def test_from_index_con_pattern_exit_2(runner, proyecto):
    _init(runner)
    _escribir_doc(Path("00_inbox"), "Libro", CUERPO_PLANO)
    Path("indice.txt").write_text("LA ACCIÓN HUMANA\n", encoding="utf-8")

    resultado = runner.invoke(
        app, ["split", "libro", "--from-index", "indice.txt", "--pattern", "^Cap"]
    )

    assert resultado.exit_code == 2
    assert "--from-index no puede combinarse con --llm ni --pattern" in resultado.output


def test_indice_sin_titulos_exit_0_amarillo(runner, proyecto):
    _init(runner)
    _escribir_doc(Path("00_inbox"), "Libro", CUERPO_PLANO)
    Path("indice.txt").write_text("# solo comentarios\n\n   \n", encoding="utf-8")

    resultado = runner.invoke(app, ["split", "libro", "--from-index", "indice.txt"])

    assert resultado.exit_code == 0
    assert "El índice 'indice.txt' no contiene ningún título." in resultado.output
    assert not (proyecto / "00_inbox" / "libro").exists()


def test_indice_inexistente_exit_2(runner, proyecto):
    _init(runner)
    _escribir_doc(Path("00_inbox"), "Libro", CUERPO_PLANO)

    resultado = runner.invoke(app, ["split", "libro", "--from-index", "no-existe.txt"])

    assert resultado.exit_code == 2
    assert not (proyecto / "00_inbox" / "libro").exists()


def test_titulo_del_indice_no_encontrado_avisa(runner, proyecto):
    _init(runner)
    _escribir_doc(Path("00_inbox"), "Libro", CUERPO_PLANO)
    Path("indice.txt").write_text(
        "LA ACCIÓN HUMANA\nNO EXISTE\nLA SOCIEDAD\n", encoding="utf-8"
    )

    resultado = runner.invoke(app, ["split", "libro", "--from-index", "indice.txt"])

    assert resultado.exit_code == 0
    assert "Aviso: no se encontró 'NO EXISTE' en el cuerpo" in resultado.output
    carpeta = proyecto / "00_inbox" / "libro"
    assert sorted(p.name for p in carpeta.glob("*.md")) == [
        "cap-01.md",
        "cap-02.md",
        "cap-03.md",
    ]


def test_ningun_titulo_del_indice_encontrado_exit_0_sin_carpeta(runner, proyecto):
    _init(runner)
    _escribir_doc(Path("00_inbox"), "Libro", CUERPO_PLANO)
    Path("indice.txt").write_text("NO EXISTE\n", encoding="utf-8")

    resultado = runner.invoke(app, ["split", "libro", "--from-index", "indice.txt"])

    assert resultado.exit_code == 0
    assert "No se encontró ningún título del índice en 'libro'" in resultado.output
    assert not (proyecto / "00_inbox" / "libro").exists()
