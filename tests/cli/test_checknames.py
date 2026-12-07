"""Tests for ``oc checknames``.

Spec: openspec/changes/add-checknames/specs/cli-layer/spec.md
"""

from pathlib import Path

import pytest
from typer.testing import CliRunner

from cli.main import _actualizar_id_frontmatter, _validar_nombre, app
from core.ingestion.assembler import ensamblar_documento
from schemas.documento import DocumentoMetadata


@pytest.fixture
def runner() -> CliRunner:
    return CliRunner()


@pytest.fixture(autouse=True)
def _terminal(monkeypatch):
    monkeypatch.setenv("COLUMNS", "200")
    monkeypatch.setenv("LINES", "60")


@pytest.fixture
def proyecto(tmp_path: Path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "00_inbox").mkdir()
    (tmp_path / "10_docs").mkdir()
    return tmp_path


@pytest.fixture(autouse=True)
def _interactivo(monkeypatch):
    monkeypatch.setattr("cli.main._es_interactivo", lambda: True)


def _escribir_doc(directorio: Path, titulo: str) -> Path:
    cuerpo = f"Cuerpo del documento {titulo}."
    doc = ensamblar_documento(
        cuerpo,
        {
            "titulo": titulo,
            "tags": [],
            "conceptos": [],
            "resumen": "Resumen del documento.",
        },
        {
            "id": "fuente-origen",
            "tipo": "pdf",
            "archivo_original": "origen.pdf",
        },
    )
    destino = directorio / f"{doc.id}.md"
    destino.write_text(doc.to_markdown(cuerpo), encoding="utf-8")
    return destino


def _id_de(ruta: Path) -> str:
    return DocumentoMetadata.desde_markdown(
        ruta.read_text(encoding="utf-8")
    ).id


def test_opcion_1_mantiene_el_nombre(runner, proyecto):
    doc = _escribir_doc(proyecto / "00_inbox", "Documento A")

    resultado = runner.invoke(app, ["checknames", "--limit", "1"], input="1\n")

    assert resultado.exit_code == 0, resultado.output
    assert doc.exists()
    assert "Archivos revisados: 1" in resultado.output
    assert "Nombres mantenidos: 1" in resultado.output
    assert "Nombres cambiados: 0" in resultado.output


def test_opcion_2_renombra_el_archivo(runner, proyecto):
    doc = _escribir_doc(proyecto / "00_inbox", "Documento A")

    resultado = runner.invoke(
        app, ["checknames", "--limit", "1"], input="2\nnuevo-nombre\n"
    )

    assert resultado.exit_code == 0, resultado.output
    assert not doc.exists()
    assert (proyecto / "00_inbox" / "nuevo-nombre.md").exists()
    assert "Nombres cambiados: 1" in resultado.output


def test_renombrar_sincroniza_el_id_del_frontmatter(runner, proyecto):
    _escribir_doc(proyecto / "00_inbox", "Documento A")

    resultado = runner.invoke(
        app, ["checknames", "--limit", "1"], input="2\nNuevo Nombre\n"
    )

    destino = proyecto / "00_inbox" / "Nuevo Nombre.md"
    assert resultado.exit_code == 0, resultado.output
    assert destino.exists()
    assert _id_de(destino) == "nuevo-nombre"
    assert _id_de(destino) == destino.stem.lower().replace(" ", "-")


def test_opcion_3_modifica_el_nombre(runner, proyecto):
    doc = _escribir_doc(proyecto / "00_inbox", "Documento A")

    resultado = runner.invoke(
        app, ["checknames", "--limit", "1"], input="3\nmodificado\n"
    )

    assert resultado.exit_code == 0, resultado.output
    assert not doc.exists()
    modificado = proyecto / "00_inbox" / "modificado.md"
    assert modificado.exists()
    assert _id_de(modificado) == "modificado"
    assert "Nombres modificados: 1" in resultado.output


def test_opcion_3_con_enter_mantiene_el_nombre(runner, proyecto):
    doc = _escribir_doc(proyecto / "00_inbox", "Documento A")

    resultado = runner.invoke(
        app, ["checknames", "--limit", "1"], input="3\n\n"
    )

    assert resultado.exit_code == 0, resultado.output
    assert doc.exists()
    assert "Nombres mantenidos: 1" in resultado.output
    assert "Nombres modificados: 0" in resultado.output
    assert "Error" not in resultado.output


def test_dry_run_no_renombra(runner, proyecto):
    doc = _escribir_doc(proyecto / "00_inbox", "Documento A")
    texto_original = doc.read_text(encoding="utf-8")

    resultado = runner.invoke(
        app,
        ["checknames", "--limit", "1", "--dry-run"],
        input="2\nnuevo-nombre\n",
    )

    assert resultado.exit_code == 0, resultado.output
    assert doc.exists()
    assert doc.read_text(encoding="utf-8") == texto_original
    assert not (proyecto / "00_inbox" / "nuevo-nombre.md").exists()
    assert "Se renombraría:" in resultado.output
    assert "Se actualizaría también el id del frontmatter:" in resultado.output
    assert "→ nuevo-nombre" in resultado.output


def test_nombre_invalido_se_repite(runner, proyecto):
    doc = _escribir_doc(proyecto / "00_inbox", "Documento A")

    resultado = runner.invoke(
        app,
        ["checknames", "--limit", "1"],
        input="2\nmalo(1)\nbueno\n",
    )

    assert resultado.exit_code == 0, resultado.output
    assert not doc.exists()
    assert (proyecto / "00_inbox" / "bueno.md").exists()
    assert "caracteres no permitidos" in resultado.output


def test_nombre_igual_en_opcion_2_es_error(runner, proyecto):
    doc = _escribir_doc(proyecto / "00_inbox", "Documento A")

    resultado = runner.invoke(
        app,
        ["checknames", "--limit", "1"],
        input="2\ndocumento-a\ncambia\n",
    )

    assert resultado.exit_code == 0, resultado.output
    assert not doc.exists()
    assert (proyecto / "00_inbox" / "cambia.md").exists()
    assert "igual al actual" in resultado.output


def test_limit_revisa_solo_los_primeros(runner, proyecto):
    _escribir_doc(proyecto / "00_inbox", "Documento A")
    _escribir_doc(proyecto / "00_inbox", "Documento B")
    _escribir_doc(proyecto / "00_inbox", "Documento C")

    resultado = runner.invoke(
        app, ["checknames", "--limit", "2"], input="1\n1\n"
    )

    assert resultado.exit_code == 0, resultado.output
    assert "Archivos revisados: 2" in resultado.output
    assert "Nombres mantenidos: 2" in resultado.output


def test_directory_revisa_una_sola_carpeta(runner, proyecto):
    _escribir_doc(proyecto / "00_inbox", "Documento A")
    _escribir_doc(proyecto / "10_docs", "Documento B")

    resultado = runner.invoke(
        app, ["checknames", "--directory", "10_docs"], input="1\n"
    )

    assert resultado.exit_code == 0, resultado.output
    assert "Archivos revisados: 1" in resultado.output


def test_colision_rechazada_vuelve_a_pedir_el_nombre(runner, proyecto):
    doc = _escribir_doc(proyecto / "00_inbox", "Documento A")
    otro = _escribir_doc(proyecto / "00_inbox", "Documento B")

    resultado = runner.invoke(
        app,
        ["checknames", "--limit", "1"],
        input="2\ndocumento-b\nn\notro\n",
    )

    assert resultado.exit_code == 0, resultado.output
    assert otro.exists()
    assert not doc.exists()
    assert (proyecto / "00_inbox" / "otro.md").exists()


def test_sin_tty_sale_con_dos(runner, proyecto, monkeypatch):
    monkeypatch.setattr("cli.main._es_interactivo", lambda: False)

    resultado = runner.invoke(app, ["checknames"])

    assert resultado.exit_code == 2
    assert "terminal interactivo" in resultado.output


def test_validar_nombre():
    assert _validar_nombre("") is not None
    assert _validar_nombre("con espacio ") is not None
    assert _validar_nombre("con_guion_bajo_") is not None
    assert _validar_nombre("malo(1)") is not None
    assert _validar_nombre("ok") is None
    assert _validar_nombre("igual", actual="igual") is not None
    assert _validar_nombre("igual", actual="igual", permitir_igual=True) is None


def test_actualizar_id_sin_frontmatter_no_falla(tmp_path: Path):
    ruta = tmp_path / "suelto.md"
    ruta.write_text("Sin frontmatter.\n", encoding="utf-8")

    assert _actualizar_id_frontmatter(ruta, "otro") is False
    assert ruta.read_text(encoding="utf-8") == "Sin frontmatter.\n"


def test_vista_contenido_sin_frontmatter_y_truncada(tmp_path: Path):
    from cli.main import _vista_contenido

    suelto = tmp_path / "suelto.md"
    suelto.write_text("Linea uno\nLinea dos\nLinea tres\n", encoding="utf-8")

    assert _vista_contenido(suelto, 10) == "Linea uno\nLinea dos\nLinea tres"
    assert _vista_contenido(suelto, 2) == "Linea uno\nLinea dos\n…"


def test_muestra_nombre_y_cuerpo_del_archivo(runner, proyecto):
    _escribir_doc(proyecto / "00_inbox", "Documento A")

    resultado = runner.invoke(app, ["checknames", "--limit", "1"], input="1\n")

    assert resultado.exit_code == 0, resultado.output
    assert "Archivo:" in resultado.output
    assert "documento-a.md" in resultado.output
    assert "Cuerpo del documento Documento A." in resultado.output
    assert "[1] Mantener nombre actual" in resultado.output
    assert "[5] Salir del comando" in resultado.output


def test_opcion_4_salta_el_archivo(runner, proyecto):
    doc = _escribir_doc(proyecto / "00_inbox", "Documento A")

    resultado = runner.invoke(app, ["checknames", "--limit", "1"], input="4\n")

    assert resultado.exit_code == 0, resultado.output
    assert doc.exists()
    assert "Archivos saltados: 1" in resultado.output
    assert "Nombres mantenidos: 0" in resultado.output


def test_opcion_5_sale_y_muestra_resumen(runner, proyecto):
    _escribir_doc(proyecto / "00_inbox", "Documento A")
    _escribir_doc(proyecto / "00_inbox", "Documento B")

    resultado = runner.invoke(app, ["checknames"], input="5\n")

    assert resultado.exit_code == 0, resultado.output
    assert "Archivos revisados: 1" in resultado.output
    assert "Resumen:" in resultado.output


def test_directory_inexistente_sale_con_dos(runner, proyecto):
    resultado = runner.invoke(
        app, ["checknames", "--directory", "no_existe"]
    )

    assert resultado.exit_code == 2
    assert "no_existe" in resultado.output
