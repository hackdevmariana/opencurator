"""CLI tests for ``oc triage``.

Spec: openspec/changes/add-triage-command/specs/cli-layer/spec.md
"""

from pathlib import Path

import pytest
from typer.testing import CliRunner

from cli.main import app


class FakeLLM:
    def __init__(self, respuesta: str = '{"categoria": "Libro", "confianza": "alta"}', falla: bool = False):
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
def proyecto(tmp_path: Path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    return tmp_path


def _init(runner: CliRunner):
    return runner.invoke(app, ["init"])


def _parchear_llm(monkeypatch, llm: FakeLLM) -> None:
    monkeypatch.setattr("cli.main.crear_llm", lambda config: llm)


def _crear_descargas(base: Path, archivos: dict[str, str]) -> Path:
    d = base / "descargas"
    d.mkdir(parents=True, exist_ok=True)
    for nombre, contenido in archivos.items():
        (d / nombre).write_text(contenido, encoding="utf-8")
    return d


def test_dry_run_no_mueve_y_sale_1_con_tabla_y_hint(runner, proyecto, monkeypatch):
    _init(runner)
    d = _crear_descargas(proyecto, {"a.md": "contenido libro", "b.txt": "contenido ensayo"})
    _parchear_llm(monkeypatch, FakeLLM())

    r = runner.invoke(app, ["triage", str(d)])

    assert r.exit_code == 1
    assert "Archivo" in r.output
    assert "Categoría propuesta" in r.output
    assert "Destino" in r.output
    assert "a.md" in r.output
    assert "triage/Libro" in r.output
    assert "Para aplicar: oc triage" in r.output
    assert "--apply" in r.output
    # no movió
    assert (d / "a.md").exists()
    assert (d / "b.txt").exists()
    assert not (d / "triage").exists()


def test_apply_mueve_a_subcarpetas(runner, proyecto, monkeypatch):
    _init(runner)
    d = _crear_descargas(proyecto, {"a.md": "libro", "b.md": "ensayo"})

    class LLMSecuencial:
        def __init__(self):
            self.n = 0

        def generar(self, prompt: str) -> str:
            self.n += 1
            if self.n == 1:
                return '{"categoria": "Libro", "confianza": "alta"}'
            return '{"categoria": "Ensayo", "confianza": "media"}'

    _parchear_llm(monkeypatch, LLMSecuencial())
    r = runner.invoke(app, ["triage", str(d), "--apply"])

    assert r.exit_code == 0
    assert (d / "triage" / "Libro" / "a.md").exists()
    assert (d / "triage" / "Ensayo" / "b.md").exists()
    assert not (d / "a.md").exists()
    assert "✓ 2 archivos clasificados" in r.output


def test_confianza_baja_marca_fila_pero_destino_igual(runner, proyecto, monkeypatch):
    _init(runner)
    d = _crear_descargas(proyecto, {"res.md": "resumen de obra"})
    _parchear_llm(monkeypatch, FakeLLM('{"categoria": "Resumen", "confianza": "baja"}'))

    r = runner.invoke(app, ["triage", str(d), "--apply"])

    assert r.exit_code == 0
    assert "Resumen" in r.output
    assert "⚠️ baja" in r.output
    assert (d / "triage" / "Resumen" / "res.md").exists()


def test_directorio_inexistente_exit_2(runner, proyecto, monkeypatch):
    _init(runner)
    _parchear_llm(monkeypatch, FakeLLM())
    r = runner.invoke(app, ["triage", "noexiste"])
    assert r.exit_code == 2
    assert "No existe el directorio" in r.output


def test_sin_config_exit_2(runner, proyecto, monkeypatch):
    # sin init, sin config.yaml
    d = proyecto / "descargas"
    d.mkdir()
    (d / "a.md").write_text("hola", encoding="utf-8")
    # no parcheamos llm; load_config debe fallar
    r = runner.invoke(app, ["triage", str(d)])
    assert r.exit_code == 2
    assert "config" in r.output.lower() or "setup" in r.output.lower()


def test_directorio_vacio_amarillo_exit_0(runner, proyecto, monkeypatch):
    _init(runner)
    d = proyecto / "descargas"
    d.mkdir()
    _parchear_llm(monkeypatch, FakeLLM())

    r = runner.invoke(app, ["triage", str(d)])
    assert r.exit_code == 0
    assert "No hay archivos para clasificar" in r.output


def test_error_llm_lectura_va_a_errores_sin_abortar(runner, proyecto, monkeypatch):
    _init(runner)
    d = proyecto / "descargas"
    d.mkdir()
    (d / "bueno.md").write_text("contenido legible", encoding="utf-8")
    # pdf basura -> pypdf falla -> error de lectura
    (d / "malo.pdf").write_bytes(b"esto no es un pdf")

    _parchear_llm(monkeypatch, FakeLLM('{"categoria": "Libro", "confianza": "alta"}'))

    r = runner.invoke(app, ["triage", str(d), "--apply"])

    assert r.exit_code == 1
    assert (d / "triage" / "Libro" / "bueno.md").exists()
    assert (d / "triage" / "errores" / "malo.pdf").exists()
    assert "Desconocido" in r.output
    assert "triage/errores" in r.output
    assert "Aviso:" in r.output


def test_destino_existente_no_sobrescribe(runner, proyecto, monkeypatch):
    _init(runner)
    d = proyecto / "descargas"
    d.mkdir()
    (d / "libro.md").write_text("nuevo contenido", encoding="utf-8")
    # destino ya existe con otro contenido
    destino = d / "triage" / "Libro"
    destino.mkdir(parents=True)
    (destino / "libro.md").write_text("original", encoding="utf-8")

    _parchear_llm(monkeypatch, FakeLLM('{"categoria": "Libro", "confianza": "alta"}'))
    r = runner.invoke(app, ["triage", str(d), "--apply"])

    # archivo original sigue en su lugar, destino no se sobreescribió
    assert (d / "libro.md").exists()
    assert (destino / "libro.md").read_text(encoding="utf-8") == "original"
    assert "Destino existe" in r.output


def test_otras_extensiones_ignoradas_con_aviso(runner, proyecto, monkeypatch):
    _init(runner)
    d = proyecto / "descargas"
    d.mkdir()
    (d / "doc.md").write_text("contenido", encoding="utf-8")
    (d / "foto.jpg").write_bytes(b"\xff\xd8\xff")
    (d / "datos.docx").write_bytes(b"PK")

    _parchear_llm(monkeypatch, FakeLLM('{"categoria": "Articulo", "confianza": "alta"}'))
    r = runner.invoke(app, ["triage", str(d), "--apply"])

    assert r.exit_code == 0
    assert (d / "triage" / "Articulo" / "doc.md").exists()
    assert (d / "foto.jpg").exists()
    assert (d / "datos.docx").exists()
    assert "ignorados" in r.output.lower()


def test_error_llm_invalido_va_a_errores(runner, proyecto, monkeypatch):
    _init(runner)
    d = _crear_descargas(proyecto, {"a.md": "texto"})
    _parchear_llm(monkeypatch, FakeLLM("no es json"))

    r = runner.invoke(app, ["triage", str(d), "--apply"])

    assert r.exit_code == 1
    assert (d / "triage" / "errores" / "a.md").exists()
    assert "Desconocido" in r.output

def test_legislacion_se_mueve_a_carpeta_legislacion(runner, proyecto, monkeypatch):
    _init(runner)
    d = _crear_descargas(proyecto, {"rd.md": "Real Decreto-ley 6/2020 BOE"})
    _parchear_llm(monkeypatch, FakeLLM('{"categoria": "Legislacion", "confianza": "alta"}'))

    r = runner.invoke(app, ["triage", str(d), "--apply"])

    assert r.exit_code == 0
    assert (d / "triage" / "Legislacion" / "rd.md").exists()
    assert "✓ 1 archivos clasificados" in r.output
