"""Tests for ``oc verify``.

Spec: openspec/changes/2026-12-10-add-vigencia-tracing/specs/cli-layer/spec.md
"""

from datetime import datetime, timezone
from pathlib import Path

import pytest
from typer.testing import CliRunner

from cli.main import app
from core.ingestion.assembler import ensamblar_documento
from core.query import leer_documento, leer_metadatos


@pytest.fixture
def runner() -> CliRunner:
    return CliRunner()


@pytest.fixture(autouse=True)
def _columnas(monkeypatch):
    monkeypatch.setenv("COLUMNS", "200")


@pytest.fixture
def proyecto(tmp_path: Path, monkeypatch) -> Path:
    monkeypatch.chdir(tmp_path)
    (tmp_path / "00_inbox").mkdir()
    (tmp_path / "10_docs").mkdir()
    return tmp_path


@pytest.fixture
def sin_proyecto(tmp_path: Path, monkeypatch) -> Path:
    monkeypatch.chdir(tmp_path)
    return tmp_path


def _escribir_doc(directorio: Path, titulo: str, doc_id: str) -> Path:
    doc = ensamblar_documento(
        "Cuerpo del documento.",
        {"titulo": titulo, "tags": [], "conceptos": [], "resumen": "Resumen."},
        {"id": "fuente-origen", "tipo": "pdf", "archivo_original": "origen.pdf"},
    )
    doc.id = doc_id
    directorio.mkdir(parents=True, exist_ok=True)
    destino = directorio / f"{doc_id}.md"
    destino.write_text(doc.to_markdown("Cuerpo del documento."), encoding="utf-8")
    return destino


CONFIG_CON_CURADOR = """version: "1.0"
curador: "Luis Pérez"
llm:
  default_provider: ollama
  providers:
    ollama:
      enabled: true
      model: qwen2.5:7b
"""


def test_verify_con_defaults(runner, proyecto):
    _escribir_doc(proyecto / "00_inbox", "Alfa", "alfa")

    resultado = runner.invoke(app, ["verify", "alfa"])

    assert resultado.exit_code == 0, resultado.output
    assert "✓ Documento 'alfa' verificado" in resultado.output
    assert "(confianza: medio)" in resultado.output
    doc = leer_metadatos(proyecto, "alfa")
    assert doc.vigencia.estado == "vigente"
    assert doc.vigencia.nivel_confianza == "medio"
    assert doc.vigencia.verificado_por == "manual"
    assert doc.vigencia.fecha_verificacion is not None


def test_verify_aplica_opciones_y_preserva_cuerpo(runner, proyecto):
    _escribir_doc(proyecto / "00_inbox", "Alfa", "alfa")
    _, cuerpo_antes = leer_documento(proyecto, "alfa")

    resultado = runner.invoke(
        app,
        [
            "verify",
            "alfa",
            "--confianza",
            "alto",
            "--fuente",
            "https://ejemplo.org",
            "--verificador",
            "luis",
        ],
    )

    assert resultado.exit_code == 0, resultado.output
    doc = leer_metadatos(proyecto, "alfa")
    assert doc.vigencia.nivel_confianza == "alto"
    assert doc.vigencia.fuente_verificacion == "https://ejemplo.org"
    assert doc.vigencia.verificado_por == "luis"
    _, cuerpo_despues = leer_documento(proyecto, "alfa")
    assert cuerpo_despues == cuerpo_antes


def test_verify_usa_el_slug_del_curador(runner, proyecto):
    (proyecto / "config.yaml").write_text(CONFIG_CON_CURADOR, encoding="utf-8")
    _escribir_doc(proyecto / "00_inbox", "Alfa", "alfa")

    resultado = runner.invoke(app, ["verify", "alfa"])

    assert resultado.exit_code == 0, resultado.output
    assert leer_metadatos(proyecto, "alfa").vigencia.verificado_por == "luis-perez"


def test_verify_caduca_en_se_guarda_a_fin_de_dia(runner, proyecto):
    _escribir_doc(proyecto / "00_inbox", "Alfa", "alfa")

    resultado = runner.invoke(app, ["verify", "alfa", "--caduca-en", "2027-01-02"])

    assert resultado.exit_code == 0, resultado.output
    doc = leer_metadatos(proyecto, "alfa")
    assert doc.vigencia.caduca_en == datetime(
        2027, 1, 2, 23, 59, 59, tzinfo=timezone.utc
    )


def test_verify_confianza_invalida_no_escribe(runner, proyecto):
    ruta = _escribir_doc(proyecto / "00_inbox", "Alfa", "alfa")
    antes = ruta.read_text(encoding="utf-8")

    resultado = runner.invoke(app, ["verify", "alfa", "--confianza", "altisimo"])

    assert resultado.exit_code == 2
    assert "Error:" in resultado.output
    for allowed in ("alto", "medio", "bajo"):
        assert allowed in resultado.output
    assert ruta.read_text(encoding="utf-8") == antes


def test_verify_caduca_en_invalido_falla(runner, proyecto):
    ruta = _escribir_doc(proyecto / "00_inbox", "Alfa", "alfa")
    antes = ruta.read_text(encoding="utf-8")

    resultado = runner.invoke(app, ["verify", "alfa", "--caduca-en", "2026-13-45"])

    assert resultado.exit_code == 2
    assert "Error:" in resultado.output
    assert "YYYY-MM-DD" in resultado.output
    assert ruta.read_text(encoding="utf-8") == antes


def test_verify_documento_desconocido_falla(runner, proyecto):
    resultado = runner.invoke(app, ["verify", "fantasma"])

    assert resultado.exit_code == 2
    assert "Error:" in resultado.output


def test_verify_sin_proyecto_falla(runner, sin_proyecto):
    resultado = runner.invoke(app, ["verify", "alfa"])

    assert resultado.exit_code == 2
    assert "Error:" in resultado.output
    assert "oc init" in resultado.output


# ---------------------------------------------------------------------------
# resolución por ruta en modo vigencia (spec: fix-verify-vigencia-paths)
# ---------------------------------------------------------------------------


def _normalizar(salida: str) -> str:
    return " ".join(salida.split())


def test_verify_ruta_absoluta_a_draft_falla_con_hint(runner, proyecto):
    draft = proyecto / "_meta" / "queue_drafts" / "jesus-huerta-de-soto.md"
    draft.parent.mkdir(parents=True, exist_ok=True)
    draft.write_text(
        '---\nentidad: "Jesús Huerta de Soto"\ntipo: autor\n---\nCuerpo.\n',
        encoding="utf-8",
    )
    antes = draft.read_bytes()
    arg = str(draft)

    resultado = runner.invoke(app, ["verify", arg])

    salida = _normalizar(resultado.output)
    assert resultado.exit_code == 2
    assert "Error:" in salida
    assert (
        f"'{arg}' existe pero no es un documento de vigencia. "
        'Para verificarlo usa: oc verify --entity "Jesús Huerta de Soto"'
    ) in salida
    assert "No existe el documento" not in salida
    assert draft.read_bytes() == antes


def test_verify_ruta_relativa_a_perfil_falla_con_hint_stem(runner, proyecto):
    perfil = proyecto / "_meta" / "perfiles" / "friedrich-hayek.md"
    perfil.parent.mkdir(parents=True, exist_ok=True)
    perfil.write_text("---\ntipo: concepto\n---\nCuerpo.\n", encoding="utf-8")
    antes = perfil.read_bytes()
    arg = "_meta/perfiles/friedrich-hayek.md"

    resultado = runner.invoke(app, ["verify", arg])

    salida = _normalizar(resultado.output)
    assert resultado.exit_code == 2
    assert "Error:" in salida
    assert (
        f"'{arg}' existe pero no es un documento de vigencia. "
        'Para verificarlo usa: oc verify --entity "friedrich-hayek"'
    ) in salida
    assert "No existe el documento" not in salida
    assert perfil.read_bytes() == antes


def test_verify_ruta_absoluta_a_documento_valido(runner, proyecto):
    ruta = _escribir_doc(proyecto / "10_docs", "Alfa", "alfa")
    _, cuerpo_antes = leer_documento(proyecto, "alfa")

    resultado = runner.invoke(app, ["verify", str(ruta)])

    assert resultado.exit_code == 0, resultado.output
    assert "✓ Documento 'alfa' verificado" in resultado.output
    assert "(confianza: medio)" in resultado.output
    assert leer_documento(proyecto, "alfa")[1] == cuerpo_antes


def test_verify_ruta_relativa_a_documento_valido(runner, proyecto):
    _escribir_doc(proyecto / "00_inbox", "Alfa", "alfa")

    resultado = runner.invoke(app, ["verify", "00_inbox/alfa.md"])

    assert resultado.exit_code == 0, resultado.output
    assert "✓ Documento 'alfa' verificado" in resultado.output


def test_verify_ruta_absoluta_con_quiet_mantiene_comportamiento(runner, proyecto):
    ruta = _escribir_doc(proyecto / "10_docs", "Alfa", "alfa")

    resultado = runner.invoke(app, ["verify", str(ruta), "--quiet"])

    assert resultado.exit_code == 0, resultado.output
    assert "✓ Documento 'alfa' verificado" in resultado.output


def test_verify_ruta_en_directorio_gestionado_invalido(runner, proyecto):
    roto = proyecto / "10_docs" / "roto.md"
    roto.write_text("sin frontmatter\n", encoding="utf-8")
    antes = roto.read_bytes()
    arg = "10_docs/roto.md"

    resultado = runner.invoke(app, ["verify", arg])

    salida = _normalizar(resultado.output)
    assert resultado.exit_code == 2
    assert (
        f"Error: '{arg}' existe pero su frontmatter no es un documento válido."
    ) in salida
    assert "--entity" not in salida
    assert roto.read_bytes() == antes


def test_verify_ruta_inexistente_mantiene_mensaje(runner, proyecto):
    resultado = runner.invoke(app, ["verify", "no/existe.md"])

    assert resultado.exit_code == 2
    assert _normalizar(resultado.output) == (
        "Error: No existe el documento 'no/existe.md'."
    )


def test_verify_directorio_no_es_candidato(runner, proyecto):
    arg = str(proyecto / "10_docs")

    resultado = runner.invoke(app, ["verify", arg])

    assert resultado.exit_code == 2
    assert f"No existe el documento '{arg}'." in _normalizar(resultado.output)


def test_verify_symlink_a_documento_valido(runner, proyecto):
    objetivo = _escribir_doc(proyecto / "10_docs", "Alfa", "alfa")
    enlace = proyecto / "10_docs" / "enlace-alfa.md"
    enlace.symlink_to(objetivo)

    resultado = runner.invoke(app, ["verify", str(enlace)])

    assert resultado.exit_code == 0, resultado.output
    assert "✓ Documento 'alfa' verificado" in resultado.output


def test_verify_symlink_roto_falla_como_no_existente(runner, proyecto):
    enlace = proyecto / "10_docs" / "roto-link.md"
    enlace.symlink_to(proyecto / "10_docs" / "ausente.md")

    resultado = runner.invoke(app, ["verify", str(enlace)])

    assert resultado.exit_code == 2
    assert f"No existe el documento '{enlace}'." in _normalizar(resultado.output)
