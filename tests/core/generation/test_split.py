"""Tests for ``core.generation.split``.

Spec: openspec/changes/add-split-command/specs/core-generation/spec.md
"""

import json
from pathlib import Path

import pytest

from core.generation.split import (
    PuntoDivision,
    detectar_secciones,
    dividir_en_capitulos,
)
from core.ingestion.assembler import ensamblar_documento
from schemas.documento import DocumentoMetadata


def _escribir_doc(
    directorio: Path,
    titulo: str,
    cuerpo: str,
    autor: list[str] | None = None,
    estado: str = "borrador",
) -> Path:
    propuestos: dict = {
        "titulo": titulo,
        "tags": [],
        "conceptos": [],
        "resumen": "Resumen.",
    }
    if autor is not None:
        propuestos["autor"] = autor
    doc = ensamblar_documento(
        cuerpo,
        propuestos,
        {"id": DocumentoMetadata.generar_id(titulo), "tipo": "pdf", "archivo_original": "origen.pdf"},
    )
    doc.revision.estado = estado
    destino = directorio / f"{doc.id}.md"
    destino.write_text(doc.to_markdown(cuerpo), encoding="utf-8")
    return destino


@pytest.fixture
def proyecto(tmp_path: Path) -> Path:
    (tmp_path / "00_inbox").mkdir()
    (tmp_path / "10_docs").mkdir()
    (tmp_path / "_meta").mkdir()
    return tmp_path


class FakeLLM:
    def __init__(self, respuesta: str):
        self.respuesta = respuesta
        self.prompts: list[str] = []

    def generar(self, prompt: str) -> str:
        self.prompts.append(prompt)
        return self.respuesta


# --- detección heurística ---------------------------------------------------


def test_detecta_patrones_por_defecto():
    cuerpo = "Capítulo 1: Inicio\ntexto\n## Subsección\nmás\nPARTE II\nfinal"

    puntos = detectar_secciones(cuerpo, "heuristica")

    assert [p.titulo_seccion for p in puntos] == [
        "Capítulo 1: Inicio",
        "Subsección",
        "PARTE II",
    ]
    assert [p.posicion for p in puntos] == [
        cuerpo.index("Capítulo 1: Inicio"),
        cuerpo.index("## Subsección"),
        cuerpo.index("PARTE II"),
    ]


def test_patron_case_insensitive():
    assert detectar_secciones("capítulo 7\n", "heuristica") == [
        PuntoDivision(0, "capítulo 7")
    ]


def test_patron_personalizado_reemplaza_los_defectos():
    cuerpo = "## Sección\nLibro 1\nLibro 2\n"

    puntos = detectar_secciones(cuerpo, "heuristica", patron=r"^Libro \d+")

    assert [p.titulo_seccion for p in puntos] == ["Libro 1", "Libro 2"]


def test_patron_invalido_falla():
    with pytest.raises(ValueError, match="Patrón inválido"):
        detectar_secciones("texto", "heuristica", patron="[")


def test_estrategia_desconocida_falla():
    with pytest.raises(ValueError, match="Estrategia inválida"):
        detectar_secciones("texto", "otra")


# --- estrategia LLM ---------------------------------------------------------


def test_llm_elige_entre_los_candidatos():
    cuerpo = "x" * 50 + "\nCapítulo 1\nuno\n" + "y" * 50 + "\nCapítulo 2\ndos\n"
    candidatos = detectar_secciones(cuerpo, "heuristica")
    llm = FakeLLM(json.dumps([candidatos[1].posicion]))

    puntos = detectar_secciones(cuerpo, "llm", llm=llm)

    assert puntos == [candidatos[1]]
    assert f"{candidatos[0].posicion}: Capítulo 1" in llm.prompts[0]
    assert f"{candidatos[1].posicion}: Capítulo 2" in llm.prompts[0]


def test_llm_ignora_posiciones_desconocidas():
    cuerpo = "\nCapítulo 1\nuno\n"
    candidatos = detectar_secciones(cuerpo, "heuristica")
    llm = FakeLLM(json.dumps([candidatos[0].posicion, 99999, "abc"]))

    assert detectar_secciones(cuerpo, "llm", llm=llm) == [candidatos[0]]


def test_llm_sin_candidatos_usa_lineas_numeradas():
    cuerpo = "Libro A\ncontenido\nLibro B\nmás contenido\n"
    llm = FakeLLM(json.dumps([1, 3]))

    puntos = detectar_secciones(cuerpo, "llm", llm=llm)

    assert [p.titulo_seccion for p in puntos] == ["Libro A", "Libro B"]
    assert [p.posicion for p in puntos] == [
        cuerpo.index("Libro A"),
        cuerpo.index("Libro B"),
    ]
    assert "1: Libro A" in llm.prompts[0]
    assert "3: Libro B" in llm.prompts[0]


def test_llm_sin_proveedor_falla():
    with pytest.raises(ValueError, match="requiere un proveedor LLM"):
        detectar_secciones("texto", "llm")


def test_llm_propaga_el_fallo():

    class Explota:
        def generar(self, prompt: str) -> str:
            raise RuntimeError("fallo simulado")

    with pytest.raises(RuntimeError, match="fallo simulado"):
        detectar_secciones("Capítulo 1\n", "llm", llm=Explota())


# --- división en capítulos --------------------------------------------------


def test_division_heuristica_escribe_capitulos(proyecto: Path):
    _escribir_doc(
        proyecto / "00_inbox",
        "La Acción Humana",
        "Capítulo 1\nuno\nCapítulo 2\ndos\n",
        autor=["Ludwig von Mises"],
        estado="pendiente_revision",
    )

    rutas = dividir_en_capitulos(proyecto, "la-accion-humana", "heuristica")

    assert [ruta.name for ruta in rutas] == ["cap-01.md", "cap-02.md"]
    carpeta = proyecto / "00_inbox" / "la-accion-humana"
    assert all(ruta.parent == carpeta for ruta in rutas)

    primero = DocumentoMetadata.desde_markdown(rutas[0].read_text(encoding="utf-8"))
    assert primero.id == "la-accion-humana-cap-01"
    assert primero.titulo == "La Acción Humana — Capítulo 1"
    assert primero.libro_original == "la-accion-humana"
    assert primero.numero_capitulo == 1
    assert primero.hash_cuerpo is None
    assert primero.revision.estado == "borrador"
    assert primero.autor == ["Ludwig von Mises"]

    cuerpo_primero = rutas[0].read_text(encoding="utf-8")
    assert "uno" in cuerpo_primero and "dos" not in cuerpo_primero
    segundo = DocumentoMetadata.desde_markdown(rutas[1].read_text(encoding="utf-8"))
    assert segundo.numero_capitulo == 2
    assert segundo.id == "la-accion-humana-cap-02"


def test_el_preambulo_es_el_primer_capitulo(proyecto: Path):
    _escribir_doc(proyecto / "00_inbox", "Libro", "Prefacio\nintro\nCapítulo 1\nuno\n")

    rutas = dividir_en_capitulos(proyecto, "libro", "heuristica")

    assert len(rutas) == 2
    primero = DocumentoMetadata.desde_markdown(rutas[0].read_text(encoding="utf-8"))
    assert primero.titulo == "Libro"
    assert primero.numero_capitulo == 1
    assert "Prefacio" in rutas[0].read_text(encoding="utf-8")
    segundo = DocumentoMetadata.desde_markdown(rutas[1].read_text(encoding="utf-8"))
    assert segundo.titulo == "Libro — Capítulo 1"


def test_sin_secciones_no_escribe_nada(proyecto: Path):
    _escribir_doc(proyecto / "00_inbox", "Libro", "Solo texto sin encabezados.\n")

    assert dividir_en_capitulos(proyecto, "libro", "heuristica") == []
    assert not (proyecto / "00_inbox" / "libro").exists()


def test_documento_inexistente_falla(proyecto: Path):
    with pytest.raises(FileNotFoundError, match="No existe el documento"):
        dividir_en_capitulos(proyecto, "no-existe", "heuristica")


def test_carpeta_de_salida_personalizada(proyecto: Path):
    _escribir_doc(proyecto / "10_docs", "Libro", "Capítulo 1\nuno\nCapítulo 2\ndos\n")

    rutas = dividir_en_capitulos(
        proyecto,
        "libro",
        "heuristica",
        salida=proyecto / "salida" / "libro",
    )

    assert all(ruta.parent == proyecto / "salida" / "libro" for ruta in rutas)
    assert len(rutas) == 2


def test_division_con_llm(proyecto: Path):
    cuerpo = "Capítulo 1\nuno\nCapítulo 2\ndos\n"
    _escribir_doc(proyecto / "00_inbox", "Libro", cuerpo)

    class FakeEligeUltimo:
        def __init__(self):
            self.prompts: list[str] = []

        def generar(self, prompt: str) -> str:
            self.prompts.append(prompt)
            posiciones = []
            for linea in prompt.splitlines():
                cabecera = linea.split(":", 1)[0].strip()
                if cabecera.isdigit():
                    posiciones.append(int(cabecera))
            return json.dumps([posiciones[-1]])

    llm = FakeEligeUltimo()
    rutas = dividir_en_capitulos(proyecto, "libro", "llm", llm=llm)

    assert len(rutas) == 2  # el preámbulo se convierte en el primer capítulo
    assert len(llm.prompts) == 1
