"""CLI tests for ``oc triage`` page-count filter.

Spec: openspec/changes/2026-12-22-add-triage-page-filter/specs/cli-layer/spec.md
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from cli.main import app


class FakeLLM:
    def __init__(self, respuesta: str | None = None, falla: bool = False):
        self.respuesta = respuesta or '{"categoria": "Libro", "confianza": "alta"}'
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
    monkeypatch.setenv("COLUMNS", "220")


@pytest.fixture
def proyecto(tmp_path: Path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    return tmp_path


def _init(runner: CliRunner):
    return runner.invoke(app, ["init"])


def _parchear_llm(monkeypatch, llm: FakeLLM) -> None:
    monkeypatch.setattr("cli.main.crear_llm", lambda config: llm)


def _copiar_pdf(destino: Path) -> Path:
    origen = Path(__file__).resolve().parents[1] / "fixtures" / "minimal.pdf"
    destino.write_bytes(origen.read_bytes())
    return destino


def test_min_pages_rechaza_corto_antes_del_llm_apply(runner, proyecto, monkeypatch):
    _init(runner)
    d = proyecto / "descargas"
    d.mkdir()
    _copiar_pdf(d / "corto.pdf")  # 1 página
    llm = FakeLLM()
    _parchear_llm(monkeypatch, llm)

    r = runner.invoke(app, ["triage", str(d), "--min-pages", "10", "--apply"])

    assert r.exit_code == 0
    assert llm.llamadas == 0
    assert (d / "triage" / "_rejected" / "corto.pdf").exists()
    assert "Rechazado (demasiado corto)" in r.output
    assert "Rechazado: corto.pdf (1 páginas, demasiado corto)" in r.output
    log = d / "_meta" / "triage_page_filter.jsonl"
    assert log.exists()
    linea = json.loads(log.read_text(encoding="utf-8").strip())
    assert list(linea.keys()) == ["timestamp", "archivo", "paginas", "motivo", "min_pages", "max_pages", "destino"]
    assert linea["archivo"] == "corto.pdf"
    assert linea["paginas"] == 1
    assert linea["motivo"] == "rechazado_demasiado_corto"
    assert linea["min_pages"] == 10
    assert linea["max_pages"] is None
    assert linea["destino"] == "triage/_rejected/corto.pdf"


def test_max_pages_rechaza_largo_apply(runner, proyecto, monkeypatch):
    _init(runner)
    d = proyecto / "descargas"
    d.mkdir()
    _copiar_pdf(d / "largo.pdf")
    llm = FakeLLM()
    _parchear_llm(monkeypatch, llm)

    # mock contar_paginas para simular 250
    import core.page_filter as pf
    real = pf.contar_paginas

    def fake_contar(ruta):
        if ruta.name == "largo.pdf":
            return 250
        return real(ruta)

    monkeypatch.setattr(pf, "contar_paginas", fake_contar)

    r = runner.invoke(app, ["triage", str(d), "--max-pages", "200", "--apply"])

    assert r.exit_code == 0
    assert llm.llamadas == 0
    assert (d / "triage" / "_rejected" / "largo.pdf").exists()
    assert "Rechazado (demasiado largo)" in r.output
    linea = json.loads((d / "_meta" / "triage_page_filter.jsonl").read_text().strip())
    assert linea["motivo"] == "rechazado_demasiado_largo"
    assert linea["paginas"] == 250


def test_dry_run_no_mueve_no_escribe_log_exit_1(runner, proyecto, monkeypatch):
    _init(runner)
    d = proyecto / "descargas"
    d.mkdir()
    _copiar_pdf(d / "corto.pdf")
    _parchear_llm(monkeypatch, FakeLLM())

    r = runner.invoke(app, ["triage", str(d), "--min-pages", "10"])

    assert r.exit_code == 1
    assert not (d / "triage").exists()
    assert not (d / "_meta" / "triage_page_filter.jsonl").exists()
    assert "Para aplicar: oc triage" in r.output
    assert "Páginas" in r.output


def test_desconocido_no_pdf_pasa_con_aviso_y_requiere_config(runner, proyecto, monkeypatch):
    _init(runner)
    d = proyecto / "descargas"
    d.mkdir()
    (d / "nota.md").write_text("hola mundo", encoding="utf-8")
    llm = FakeLLM('{"categoria": "Ensayo", "confianza": "alta"}')
    _parchear_llm(monkeypatch, llm)

    r = runner.invoke(app, ["triage", str(d), "--min-pages", "10", "--apply"])

    assert r.exit_code == 0
    assert llm.llamadas == 1
    assert "páginas desconocidas" in r.output.lower()
    assert "desconocido" in r.output.lower()
    assert (d / "triage" / "Ensayo" / "nota.md").exists()
    assert not (d / "_meta" / "triage_page_filter.jsonl").exists()


def test_todos_rechazados_no_requiere_config(runner, proyecto, monkeypatch):
    # sin init/config
    d = proyecto / "descargas"
    d.mkdir()
    _copiar_pdf(d / "corto.pdf")

    def no_llm(config):
        raise AssertionError("no debe llamarse crear_llm")

    monkeypatch.setattr("cli.main.crear_llm", no_llm)
    monkeypatch.setattr("cli.main.load_config", lambda: (_ for _ in ()).throw(AssertionError("no debe cargar config")))

    r = runner.invoke(app, ["triage", str(d), "--min-pages", "10", "--apply"])

    assert r.exit_code == 0
    assert (d / "triage" / "_rejected" / "corto.pdf").exists()
    assert (d / "_meta" / "triage_page_filter.jsonl").exists()


def test_sin_flags_comportamiento_actual_sin_columna_paginas(runner, proyecto, monkeypatch):
    _init(runner)
    d = proyecto / "descargas"
    d.mkdir()
    (d / "a.md").write_text("hola", encoding="utf-8")
    _parchear_llm(monkeypatch, FakeLLM('{"categoria": "Libro", "confianza": "alta"}'))

    r = runner.invoke(app, ["triage", str(d)])

    assert r.exit_code == 1
    assert "Páginas" not in r.output
    assert "Aceptados por páginas" not in r.output


def test_flags_invalidos_exit_2(runner, proyecto, monkeypatch):
    _init(runner)
    d = proyecto / "descargas"
    d.mkdir()
    _copiar_pdf(d / "a.pdf")
    _parchear_llm(monkeypatch, FakeLLM())

    r = runner.invoke(app, ["triage", str(d), "--min-pages", "20", "--max-pages", "10"])
    assert r.exit_code == 2
    assert "min-pages" in r.output.lower() or "mayor" in r.output.lower()


def test_colision_rechazado_no_sobrescribe_ni_loguea(runner, proyecto, monkeypatch):
    _init(runner)
    d = proyecto / "descargas"
    d.mkdir()
    _copiar_pdf(d / "corto.pdf")
    destino = d / "triage" / "_rejected"
    destino.mkdir(parents=True)
    (destino / "corto.pdf").write_bytes(b"ORIGINAL")
    _parchear_llm(monkeypatch, FakeLLM())

    r = runner.invoke(app, ["triage", str(d), "--min-pages", "10", "--apply"])

    assert r.exit_code == 0
    assert (destino / "corto.pdf").read_bytes() == b"ORIGINAL"
    assert "Destino existe" in r.output
    assert not (d / "_meta" / "triage_page_filter.jsonl").exists()


def test_filtro_activo_aceptado_sigue_a_clasificacion(runner, proyecto, monkeypatch):
    _init(runner)
    d = proyecto / "descargas"
    d.mkdir()
    _copiar_pdf(d / "ok.pdf")
    llm = FakeLLM('{"categoria": "Ensayo", "confianza": "alta"}')
    _parchear_llm(monkeypatch, llm)

    r = runner.invoke(app, ["triage", str(d), "--min-pages", "1", "--apply"])

    assert r.exit_code == 0
    assert llm.llamadas == 1
    assert (d / "triage" / "Ensayo" / "ok.pdf").exists()
    assert "Aceptados por páginas: 1" in r.output
