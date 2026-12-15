"""Tests for core.classification.triage.

Spec: openspec/changes/add-triage-command/specs/core-classification/spec.md
"""

from pathlib import Path

import pytest

from core.classification.triage import (
    CATEGORIAS,
    MAX_CHARS,
    PAGINAS_TRIAGE,
    Clasificacion,
    clasificar_archivo,
    extraer_texto,
    prompt_clasificacion,
)


class FakeLLM:
    def __init__(self, respuesta: str):
        self.respuesta = respuesta
        self.ultimo_prompt: str | None = None

    def generar(self, prompt: str) -> str:
        self.ultimo_prompt = prompt
        return self.respuesta


FIXTURE_PDF = Path("tests/fixtures/minimal.pdf")


def test_prompt_contiene_9_categorias_y_definiciones() -> None:
    prompt = prompt_clasificacion("texto de prueba")
    assert len(CATEGORIAS) == 9
    for categoria in CATEGORIAS:
        assert categoria in prompt
    # definiciones/ejemplos clave
    assert "ISBN" in prompt
    assert "precio" in prompt
    assert "QR" in prompt
    assert "Anuncio" in prompt
    assert "Resumen" in prompt
    assert "Reseña" in prompt or "Resena" in prompt
    # Legislacion
    assert "Legislacion" in prompt
    assert "Real Decreto 463/2020" in prompt
    assert "Ley Orgánica 3/2018" in prompt
    assert "BOE-A-2020-4567" in prompt
    assert "jurídico" in prompt
    # distinción explícita
    assert "no un Libro" in prompt
    assert "fuente primaria" in prompt.lower()
    assert "promocional" in prompt.lower()


def test_prompt_exige_json_estricto() -> None:
    prompt = prompt_clasificacion("hola")
    assert '"categoria"' in prompt
    assert '"confianza"' in prompt
    assert "alta|media|baja" in prompt
    assert "SOLO" in prompt


def test_clasificar_valido_devuelve_clasificacion() -> None:
    llm = FakeLLM('{"categoria": "Ensayo", "confianza": "alta"}')
    resultado = clasificar_archivo("texto", llm)
    assert isinstance(resultado, Clasificacion)
    assert resultado.categoria == "Ensayo"
    assert resultado.confianza == "alta"


def test_clasificar_acepta_code_fences() -> None:
    llm = FakeLLM('```json\n{"categoria": "Libro", "confianza": "media"}\n```')
    resultado = clasificar_archivo("texto", llm)
    assert resultado.categoria == "Libro"
    assert resultado.confianza == "media"


def test_regresion_promocional_isbn_precio_qr_es_anuncio() -> None:
    texto = (
        "Gran oferta editorial. ISBN 978-1-23-456789-0. Precio: $19.99. "
        "Escanea el QR de compra. Folleto promocional de lanzamiento."
    )
    llm = FakeLLM('{"categoria": "Anuncio", "confianza": "alta"}')
    resultado = clasificar_archivo(texto, llm)
    assert resultado.categoria == "Anuncio"
    # el prompt enviado debe contener el texto y las definiciones
    assert "ISBN" in llm.ultimo_prompt
    assert "QR" in llm.ultimo_prompt

def test_regresion_real_decreto_boe_es_legislacion() -> None:
    texto = (
        "Real Decreto-ley 6/2020, de 10 de marzo, por el que se adoptan "
        "determinadas medidas urgentes en el ámbito económico. BOE-A-2020-3434. "
        "Artículo 1. Objeto. Disposiciones adicionales."
    )
    llm = FakeLLM('{"categoria": "Legislacion", "confianza": "alta"}')
    resultado = clasificar_archivo(texto, llm)
    assert resultado.categoria == "Legislacion"
    assert resultado.confianza == "alta"
    # el prompt enviado debe contener la definición/ejemplos de Legislacion
    assert "Legislacion" in llm.ultimo_prompt
    assert "Real Decreto 463/2020" in llm.ultimo_prompt
    assert "BOE-A-2020-4567" in llm.ultimo_prompt
    assert "Real Decreto" in llm.ultimo_prompt


def test_clasificar_json_invalido_lanza() -> None:
    llm = FakeLLM("esto no es json")
    with pytest.raises(ValueError):
        clasificar_archivo("texto", llm)


def test_clasificar_categoria_fuera_del_set_lanza() -> None:
    llm = FakeLLM('{"categoria": "Novela", "confianza": "alta"}')
    with pytest.raises(ValueError):
        clasificar_archivo("texto", llm)


def test_clasificar_confianza_invalida_lanza() -> None:
    llm = FakeLLM('{"categoria": "Libro", "confianza": "segura"}')
    with pytest.raises(ValueError):
        clasificar_archivo("texto", llm)


def test_clasificar_sin_campos_lanza() -> None:
    llm = FakeLLM('{"categoria": "Libro"}')
    with pytest.raises(ValueError):
        clasificar_archivo("texto", llm)


def test_extraer_texto_md_txt_truncado(tmp_path: Path) -> None:
    ruta = tmp_path / "largo.txt"
    ruta.write_text("A" * (MAX_CHARS + 500), encoding="utf-8")
    texto = extraer_texto(ruta)
    assert len(texto) == MAX_CHARS


def test_extraer_texto_md_lee_directo(tmp_path: Path) -> None:
    ruta = tmp_path / "nota.md"
    ruta.write_text("# Título\n\nContenido.", encoding="utf-8")
    assert extraer_texto(ruta) == "# Título\n\nContenido."


def test_extraer_texto_pdf_fixture() -> None:
    assert FIXTURE_PDF.exists()
    texto = extraer_texto(FIXTURE_PDF)
    assert isinstance(texto, str)
    assert len(texto) > 0


def test_extraer_pdf_respeta_limite_paginas(tmp_path: Path, monkeypatch) -> None:
    # simula un PDF de 10 páginas con PdfReader falso
    class FakePage:
        def __init__(self, n: int):
            self.n = n

        def extract_text(self):
            return f"pagina-{self.n}"

    class FakeReader:
        def __init__(self, archivo):
            self.pages = [FakePage(i) for i in range(10)]

    monkeypatch.setattr("core.classification.triage.PdfReader", FakeReader)
    ruta = tmp_path / "grande.pdf"
    ruta.write_bytes(b"%PDF-fake")
    texto = extraer_texto(ruta)
    # solo las primeras PAGINAS_TRIAGE
    assert "pagina-0" in texto
    assert f"pagina-{PAGINAS_TRIAGE - 1}" in texto
    assert f"pagina-{PAGINAS_TRIAGE}" not in texto


def test_extraer_texto_archivo_inexistente_lanza(tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        extraer_texto(tmp_path / "noexiste.txt")


def test_extraer_texto_vacio_lanza(tmp_path: Path) -> None:
    ruta = tmp_path / "vacio.txt"
    ruta.write_text("   \n  ", encoding="utf-8")
    with pytest.raises(ValueError):
        extraer_texto(ruta)
