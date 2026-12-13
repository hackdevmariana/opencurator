"""Tests for PDF metadata extraction and proposed filenames.

Spec: openspec/changes/2026-12-12-add-rename-pdfs/specs/core-extraction/spec.md
"""

import json
from pathlib import Path

import pytest

from core.extraction import pdf_metadata
from core.extraction.pdf_metadata import (
    ErrorExtraccion,
    ExtraccionPdf,
    construir_nombre_pdf,
    extraer_metadatos_pdf,
)


class FakeLLM:
    def __init__(self, respuesta: str = "", falla: bool = False) -> None:
        self.respuesta = respuesta
        self.falla = falla
        self.prompts: list[str] = []

    def generar(self, prompt: str) -> str:
        self.prompts.append(prompt)
        if self.falla:
            raise ValueError("Ollama no responde")
        return self.respuesta


def _json(autor: str, titulo: str) -> str:
    return json.dumps({"autor": autor, "titulo": titulo})


@pytest.fixture
def pdf(tmp_path: Path, monkeypatch) -> Path:
    ruta = tmp_path / "12345.pdf"
    ruta.write_bytes(b"%PDF-1.4 contenido falso")
    monkeypatch.setattr(
        pdf_metadata,
        "_texto_paginas",
        lambda ruta, paginas=pdf_metadata.PAGINAS_LEIDAS: "Texto del inicio",
    )
    return ruta


def test_json_valido_devuelve_extraccion(pdf):
    llm = FakeLLM(_json("Gabriel García Márquez", "Cien años de soledad"))

    extraccion = extraer_metadatos_pdf(pdf, llm)

    assert extraccion == ExtraccionPdf(
        autor="Gabriel García Márquez", titulo="Cien años de soledad"
    )
    assert "Texto del inicio" in llm.prompts[0]
    assert '"autor"' in llm.prompts[0]


def test_json_valido_en_bloque_de_codigo(pdf):
    llm = FakeLLM("```json\n" + _json("Murray N. Rothbard", "La inflación") + "\n```")

    extraccion = extraer_metadatos_pdf(pdf, llm)

    assert extraccion.autor == "Murray N. Rothbard"
    assert extraccion.titulo == "La inflación"


def test_claves_extra_se_ignoran(pdf):
    llm = FakeLLM(json.dumps({"autor": "A", "titulo": "T", "otro": 1}))

    assert extraer_metadatos_pdf(pdf, llm).titulo == "T"


def test_json_invalido_lanza_error_extraccion(pdf):
    llm = FakeLLM("No sé de qué libro se trata.")

    with pytest.raises(ErrorExtraccion) as excinfo:
        extraer_metadatos_pdf(pdf, llm)

    assert excinfo.value.motivo == "json_invalido"
    assert isinstance(excinfo.value, ValueError)


def test_json_que_no_es_objeto_lanza_error(pdf):
    llm = FakeLLM('["autor", "titulo"]')

    with pytest.raises(ErrorExtraccion) as excinfo:
        extraer_metadatos_pdf(pdf, llm)

    assert excinfo.value.motivo == "json_invalido"


@pytest.mark.parametrize(
    "respuesta",
    [
        json.dumps({"autor": "", "titulo": "Cien años de soledad"}),
        json.dumps({"autor": "García Márquez", "titulo": ""}),
        json.dumps({"autor": "García Márquez"}),
        json.dumps({"autor": 42, "titulo": "Cien años de soledad"}),
    ],
)
def test_campos_vacios_lanzan_error_extraccion(pdf, respuesta):
    llm = FakeLLM(respuesta)

    with pytest.raises(ErrorExtraccion) as excinfo:
        extraer_metadatos_pdf(pdf, llm)

    assert excinfo.value.motivo == "campos_vacios"


def test_pdf_sin_texto_no_llama_al_llm(pdf, monkeypatch):
    monkeypatch.setattr(
        pdf_metadata, "_texto_paginas", lambda ruta, paginas=3: "   "
    )
    llm = FakeLLM(_json("A", "T"))

    with pytest.raises(ErrorExtraccion) as excinfo:
        extraer_metadatos_pdf(pdf, llm)

    assert excinfo.value.motivo == "sin_texto"
    assert llm.prompts == []


def test_error_de_transporte_propaga_sin_envolver(pdf):
    llm = FakeLLM(falla=True)

    with pytest.raises(ValueError) as excinfo:
        extraer_metadatos_pdf(pdf, llm)

    assert not isinstance(excinfo.value, ErrorExtraccion)
    assert "Ollama no responde" in str(excinfo.value)


@pytest.mark.parametrize(
    "autor, titulo, esperado",
    [
        (
            "Gabriel García Márquez",
            "Cien años de soledad",
            "Gabriel_Garcia_Marquez__Cien_anos_de_soledad.pdf",
        ),
        (
            "Murray N. Rothbard",
            "La inflación como impuesto",
            "Murray_N_Rothbard__La_inflacion_como_impuesto.pdf",
        ),
        (
            "  Año ñandú  ",
            "¿Título: raro? *test*",
            "Ano_nandu__Titulo_raro_test.pdf",
        ),
    ],
)
def test_construir_nombre_pdf(autor, titulo, esperado):
    assert construir_nombre_pdf(autor, titulo) == esperado


def _pdf_con_texto(texto: str) -> bytes:
    """Build a minimal one-page PDF whose text layer contains ``texto``."""
    contenido = f"BT /F1 12 Tf 72 720 Td ({texto}) Tj ET".encode("latin-1")
    objetos = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
        b"/Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length "
        + str(len(contenido)).encode()
        + b" >>\nstream\n"
        + contenido
        + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    salida = b"%PDF-1.4\n"
    offsets = []
    for numero, objeto in enumerate(objetos, start=1):
        offsets.append(len(salida))
        salida += f"{numero} 0 obj\n".encode() + objeto + b"\nendobj\n"
    inicio_xref = len(salida)
    salida += f"xref\n0 {len(objetos) + 1}\n".encode()
    salida += b"0000000000 65535 f \n"
    for offset in offsets:
        salida += f"{offset:010d} 00000 n \n".encode()
    salida += (
        f"trailer\n<< /Size {len(objetos) + 1} /Root 1 0 R >>\n"
        f"startxref\n{inicio_xref}\n%%EOF\n"
    ).encode()
    return salida


def test_lee_un_pdf_real_con_pypdf(tmp_path):
    ruta = tmp_path / "real.pdf"
    ruta.write_bytes(_pdf_con_texto("Hola mundo desde pypdf"))

    texto = pdf_metadata._texto_paginas(ruta)

    assert "Hola mundo desde pypdf" in texto


def test_extraccion_completa_sobre_pdf_real(tmp_path):
    ruta = tmp_path / "real.pdf"
    ruta.write_bytes(_pdf_con_texto("Hola mundo desde pypdf"))
    llm = FakeLLM(_json("Autor Real", "Título Real"))

    extraccion = extraer_metadatos_pdf(ruta, llm)

    assert extraccion == ExtraccionPdf("Autor Real", "Título Real")
    assert "Hola mundo desde pypdf" in llm.prompts[0]


REGLA_AUTOR_VERBATIM = (
    "CRITICAL: Extract the AUTHOR who wrote the document, not the subject "
    "discussed. If the filename suggests an author (e.g., 'Mueller - "
    "Menger.pdf'), the author is Mueller. If unsure, return empty fields "
    "rather than guessing."
)


def test_prompt_incluye_el_stem_del_fichero(tmp_path, monkeypatch):
    monkeypatch.setattr(
        pdf_metadata,
        "_texto_paginas",
        lambda ruta, paginas=pdf_metadata.PAGINAS_LEIDAS: "Texto del inicio",
    )
    ruta = tmp_path / "Mueller - Menger.pdf"
    ruta.write_bytes(b"%PDF-1.4 contenido falso")
    llm = FakeLLM(_json("Mueller", "Título"))

    extraer_metadatos_pdf(ruta, llm)

    assert "Mueller - Menger" in llm.prompts[0]


def test_prompt_contiene_la_regla_critical_verbatim(pdf):
    llm = FakeLLM(_json("Autor", "Título"))

    extraer_metadatos_pdf(pdf, llm)

    assert REGLA_AUTOR_VERBATIM in llm.prompts[0]
