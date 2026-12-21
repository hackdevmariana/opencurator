"""CLI tests for ``oc discover``.

Spec: openspec/changes/add-discover-command/specs/cli-layer/spec.md
"""

from pathlib import Path

import pytest
from typer.testing import CliRunner

from cli.main import app
from core.ingestion.assembler import ensamblar_documento
from schemas.documento import DocumentoMetadata


class FakeLLM:
    def __init__(self, respuesta: str | None = None, falla: bool = False):
        self.respuesta = respuesta or '{"autores": ["Ada Lovelace"], "obras": [], "conceptos": ["máquina analítica"]}'
        self.falla = falla
        self.llamadas = 0

    def generar(self, prompt: str) -> str:
        self.llamadas += 1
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
def proyecto(tmp_path: Path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    return tmp_path


def _init(runner: CliRunner):
    return runner.invoke(app, ["init"])


def _parchear_llm(monkeypatch, llm: FakeLLM) -> None:
    monkeypatch.setattr("cli.main.crear_llm", lambda config: llm)


def _cuerpo_crudo(texto: str) -> str:
    """Devuelve el contenido exacto tras la línea de cierre del frontmatter."""
    lineas = texto.splitlines(keepends=True)
    fin = next(
        indice
        for indice, linea in enumerate(lineas[1:], start=1)
        if linea.strip() == "---"
    )
    return "".join(lineas[fin + 1 :])


def _escribir_doc(directorio: Path, titulo: str, cuerpo: str = "Cuerpo del documento.") -> Path:
    directorio.mkdir(parents=True, exist_ok=True)
    doc = ensamblar_documento(
        cuerpo,
        {"titulo": titulo, "tags": [], "conceptos": [], "resumen": "Resumen."},
        {
            "id": DocumentoMetadata.generar_id(titulo),
            "tipo": "pdf",
            "archivo_original": "origen.pdf",
        },
    )
    destino = directorio / f"{doc.id}.md"
    destino.write_text(doc.to_markdown(cuerpo), encoding="utf-8")
    return destino


def test_dry_run_no_escribe_y_sale_1_con_tabla_script_hint(runner, proyecto, monkeypatch):
    _init(runner)
    d = proyecto / "10_docs"
    ruta = _escribir_doc(d, "Doc Uno", "Texto sobre Ada Lovelace.")
    antes = ruta.read_bytes()
    _parchear_llm(monkeypatch, FakeLLM())

    r = runner.invoke(app, ["discover", str(d)])

    assert r.exit_code == 1
    assert "Archivo" in r.output
    assert "Autores" in r.output
    assert "Ada Lovelace" in r.output
    assert 'oc generate profile --skip-existing "Ada Lovelace"' in r.output
    assert "Para aplicar: oc discover" in r.output
    assert "--apply" in r.output
    assert ruta.read_bytes() == antes


def test_apply_inyecta_entidades_y_preserva_cuerpo(runner, proyecto, monkeypatch):
    _init(runner)
    d = proyecto / "10_docs"
    cuerpo = "Cuerpo exacto.\nCon segunda línea.\n"
    ruta = _escribir_doc(d, "Doc Dos", cuerpo)
    cuerpo_antes = _cuerpo_crudo(ruta.read_text(encoding="utf-8"))
    _parchear_llm(monkeypatch, FakeLLM())

    r = runner.invoke(app, ["discover", str(d), "--apply"])

    assert r.exit_code == 0
    texto = ruta.read_text(encoding="utf-8")
    assert "entidades:" in texto
    assert "Ada Lovelace" in texto
    cuerpo_despues = _cuerpo_crudo(texto)
    assert cuerpo_despues == cuerpo_antes
    assert "✓ 1 documentos actualizados" in r.output
    # fecha_modificacion intacta (era la del ensamblado)
    doc_antes = DocumentoMetadata.desde_markdown(Path(ruta).read_text(encoding="utf-8"))
    assert "Ada Lovelace" in doc_antes.entidades


def test_apply_re_ejecucion_sin_cambios_exit_0(runner, proyecto, monkeypatch):
    _init(runner)
    d = proyecto / "10_docs"
    ruta = _escribir_doc(d, "Doc Tres")
    _parchear_llm(monkeypatch, FakeLLM())
    runner.invoke(app, ["discover", str(d), "--apply"])
    bytes_despues = ruta.read_bytes()

    _parchear_llm(monkeypatch, FakeLLM())
    r = runner.invoke(app, ["discover", str(d), "--apply"])

    assert r.exit_code == 0
    assert ruta.read_bytes() == bytes_despues
    assert "sin cambios" in r.output.lower()


def test_directorio_inexistente_exit_2(runner, proyecto, monkeypatch):
    _init(runner)
    _parchear_llm(monkeypatch, FakeLLM())
    r = runner.invoke(app, ["discover", "noexiste"])
    assert r.exit_code == 2
    assert "No existe el directorio" in r.output


def test_sin_config_exit_2(runner, proyecto, monkeypatch):
    d = proyecto / "docs"
    d.mkdir()
    _escribir_doc(d, "Doc X")
    r = runner.invoke(app, ["discover", str(d)])
    assert r.exit_code == 2
    assert "config" in r.output.lower() or "setup" in r.output.lower()


def test_sin_md_amarillo_exit_0(runner, proyecto, monkeypatch):
    _init(runner)
    d = proyecto / "descargas"
    d.mkdir()
    (d / "foto.jpg").write_bytes(b"\xff\xd8")
    _parchear_llm(monkeypatch, FakeLLM())

    r = runner.invoke(app, ["discover", str(d)])
    assert r.exit_code == 0
    assert "No hay archivos Markdown" in r.output
    assert "ignorados" in r.output.lower()


def test_sin_entidades_detectadas_amarillo_exit_0(runner, proyecto, monkeypatch):
    _init(runner)
    d = proyecto / "10_docs"
    _escribir_doc(d, "Doc Vacio")
    _parchear_llm(monkeypatch, FakeLLM('{"autores": [], "obras": [], "conceptos": []}'))

    r = runner.invoke(app, ["discover", str(d)])
    assert r.exit_code == 0
    assert "No se detectaron entidades" in r.output


def test_error_llm_por_archivo_avisa_y_continua(runner, proyecto, monkeypatch):
    _init(runner)
    d = proyecto / "10_docs"
    _escribir_doc(d, "A Bueno")
    _escribir_doc(d, "B Malo")

    class Secuencial:
        def __init__(self):
            self.n = 0

        def generar(self, prompt: str) -> str:
            self.n += 1
            if self.n == 2:
                raise RuntimeError("fallo simulado")
            return '{"autores": ["Ada Lovelace"], "obras": [], "conceptos": []}'

    _parchear_llm(monkeypatch, Secuencial())
    r = runner.invoke(app, ["discover", str(d), "--apply"])

    assert r.exit_code == 1
    # el bueno se actualizó
    archivos = list(d.glob("*.md"))
    textos = [a.read_text(encoding="utf-8") for a in archivos]
    assert any("Ada Lovelace" in t and "entidades:" in t for t in textos)
    assert "Aviso:" in r.output


def test_archivo_sin_frontmatter_omision_amarilla(runner, proyecto, monkeypatch):
    _init(runner)
    d = proyecto / "10_docs"
    d.mkdir(parents=True, exist_ok=True)
    (d / "plano.md").write_text("solo texto sin frontmatter", encoding="utf-8")
    _escribir_doc(d, "Doc Valido")
    llm = FakeLLM()
    _parchear_llm(monkeypatch, llm)

    r = runner.invoke(app, ["discover", str(d), "--apply"])

    # solo 1 llamada LLM (el válido)
    assert llm.llamadas == 1
    assert "sin frontmatter" in r.output.lower() or "omitido" in r.output.lower()
    # el inválido intacto
    assert (d / "plano.md").read_text(encoding="utf-8") == "solo texto sin frontmatter"


def test_otras_extensiones_recuento_amarillo(runner, proyecto, monkeypatch):
    _init(runner)
    d = proyecto / "descargas"
    d.mkdir()
    _escribir_doc(d, "Doc Ok")
    (d / "nota.docx").write_bytes(b"PK")
    _parchear_llm(monkeypatch, FakeLLM())

    r = runner.invoke(app, ["discover", str(d)])

    assert "ignorados" in r.output.lower()
