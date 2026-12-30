"""Tests CLI para oc scan.

Spec: openspec/changes/add-scan-command/specs/cli-layer/spec.md
"""

from __future__ import annotations

from pathlib import Path

import pytest
from typer.testing import CliRunner

from cli.main import app
from core.queue import ARCHIVO_COLA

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


def _cola(proyecto: Path) -> str:
    ruta = proyecto / ARCHIVO_COLA
    return ruta.read_text(encoding="utf-8") if ruta.exists() else ""


def test_scan_dry_run_reporta_no_escribe_y_exit_1(runner, proyecto):
    _init(runner)
    (proyecto / "config.yaml").unlink()
    notas = proyecto / "notas"
    notas.mkdir()
    (notas / "a.md").write_text("[[Ada Lovelace]] y $Charles Murray$", encoding="utf-8")

    r = runner.invoke(app, ["scan", "notas"])

    assert r.exit_code == 1
    assert "Scan:" in r.output
    assert "Enlaces" in r.output
    assert "Nuevas" in r.output
    assert "Ada Lovelace" in r.output
    assert "Charles Murray" in r.output
    assert "Para aplicar: oc scan notas --apply" in r.output
    # dry-run: no crea la cola
    assert not (proyecto / ARCHIVO_COLA).exists()


def test_scan_apply_añade_solo_nuevas_y_preserva_cola(runner, proyecto):
    _init(runner)
    (proyecto / "config.yaml").unlink()
    # perfil existente + item en cola
    perfil = proyecto / "_meta" / "perfiles" / "ada-lovelace.md"
    perfil.parent.mkdir(parents=True, exist_ok=True)
    perfil.write_text("---\nentidad: Ada Lovelace\n---\n", encoding="utf-8")
    cola = proyecto / "_meta" / "queue.md"
    cola.write_text("# Cola de intenciones\n\n- [ ] [autor] Charles Murray\n", encoding="utf-8")
    antes = cola.read_text(encoding="utf-8")

    notas = proyecto / "notas"
    notas.mkdir()
    (notas / "a.md").write_text("[[Ada Lovelace]] [[Charles Murray]] [[Alan Turing]]", encoding="utf-8")

    r = runner.invoke(app, ["scan", "notas", "--apply"])

    assert r.exit_code == 0
    assert "✓ 1 ítem(s) añadidos a la cola" in r.output
    contenido = _cola(proyecto)
    assert contenido.startswith("# Cola de intenciones\n\n")
    assert "- [ ] [autor] Charles Murray\n" in contenido  # intacta
    assert contenido.count("[autor] Charles Murray") == 1
    assert "- [ ] [autor] Alan Turing" in contenido
    assert "Ada Lovelace" not in contenido.split("Charles Murray", 1)[1]  # no añadida


def test_scan_idempotente_segunda_ejecucion(runner, proyecto):
    _init(runner)
    notas = proyecto / "notas"
    notas.mkdir()
    (notas / "a.md").write_text("[[Ada Lovelace]]", encoding="utf-8")

    r1 = runner.invoke(app, ["scan", "notas", "--apply"])
    r2 = runner.invoke(app, ["scan", "notas", "--apply"])

    assert r1.exit_code == 0
    assert r2.exit_code == 0
    assert "Aviso: sin cambios" in r2.output
    lineas = [l for l in _cola(proyecto).splitlines() if l.startswith("- [")]
    assert lineas == ["- [ ] [autor] Ada Lovelace"]


def test_scan_tipo_invalido_exit_2(runner, proyecto):
    _init(runner)
    (proyecto / "notas").mkdir()
    (proyecto / "notas" / "a.md").write_text("[[X]]", encoding="utf-8")

    r = runner.invoke(app, ["scan", "notas", "--tipo", "foo"])

    assert r.exit_code == 2
    assert "Error:" in r.output
    assert "autor" in r.output


def test_scan_proyecto_no_inicializado_exit_2(runner, proyecto):
    (proyecto / "a.md").write_text("[[Ada]]", encoding="utf-8")
    r = runner.invoke(app, ["scan", "."])
    assert r.exit_code == 2
    assert "Error:" in r.output
    assert "oc init" in r.output


def test_scan_archivo_ilegible_avisa_y_sigue(runner, proyecto):
    _init(runner)
    notas = proyecto / "notas"
    notas.mkdir()
    (notas / "malo.md").write_bytes(b"\xff\xfe")
    (notas / "bueno.md").write_text("[[Ada Lovelace]]", encoding="utf-8")

    r = runner.invoke(app, ["scan", "notas", "--apply"])

    assert r.exit_code == 1  # hubo fallos de lectura
    assert "Aviso:" in r.output
    assert "malo.md" in r.output
    assert "✓ 1 ítem(s) añadidos a la cola" in r.output
    assert "[autor] Ada Lovelace" in _cola(proyecto)


def test_scan_sin_enlaces_exit_0(runner, proyecto):
    _init(runner)
    notas = proyecto / "notas"
    notas.mkdir()
    (notas / "a.md").write_text("Nada que ver aquí.", encoding="utf-8")

    r = runner.invoke(app, ["scan", "notas"])

    assert r.exit_code == 0
    assert "No se detectaron enlaces" in r.output


def test_scan_excluye_00_inbox_y_meta_pero_respeta_path_explicito(runner, proyecto):
    _init(runner)
    (proyecto / "00_inbox" / "doc").mkdir(parents=True)
    (proyecto / "00_inbox" / "doc" / "cap.md").write_text("[[Capítulo]]", encoding="utf-8")
    (proyecto / "10_docs").mkdir(exist_ok=True)
    (proyecto / "10_docs" / "nota.md").write_text("[[Nota]]", encoding="utf-8")

    r = runner.invoke(app, ["scan", "."])
    assert "Capítulo" not in r.output
    assert "Nota" in r.output

    # path explícito a directorio excluido: se honra
    r2 = runner.invoke(app, ["scan", "00_inbox"])
    assert r2.exit_code == 1
    assert "Capítulo" in r2.output
