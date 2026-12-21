"""Tests for core.discovery.

Spec: openspec/changes/add-discover-command/specs/core-discovery/spec.md
"""

from pathlib import Path

import pytest

from schemas.documento import DocumentoMetadata

from core.discovery import (
    EntidadesDescubiertas,
    MAX_CHARS_DESCUBRIMIENTO,
    descubrir_entidades,
    fusionar_entidades,
    inyectar_entidades,
    prompt_descubrimiento,
)


class FakeLLM:
    def __init__(self, respuesta: str):
        self.respuesta = respuesta
        self.ultimo_prompt: str | None = None

    def generar(self, prompt: str) -> str:
        self.ultimo_prompt = prompt
        return self.respuesta


def test_prompt_filtro_ruido_y_json_estricto() -> None:
    prompt = prompt_descubrimiento("Ada Lovelace escribió sobre la máquina analítica.")
    assert '"autores"' in prompt
    assert '"obras"' in prompt
    assert '"conceptos"' in prompt
    assert "Juan comentó" in prompt  # ejemplo de ruido a ignorar
    assert "Autores/Pensadores" in prompt
    assert "Conceptos Técnicos" in prompt
    assert "SOLO" in prompt


def test_prompt_trunca_a_max_chars() -> None:
    texto = "X" * (MAX_CHARS_DESCUBRIMIENTO + 500)
    prompt = prompt_descubrimiento(texto)
    # el texto completo largo no debe estar; sí el prefijo truncado
    assert "X" * (MAX_CHARS_DESCUBRIMIENTO + 1) not in prompt
    assert "X" * 100 in prompt


def test_descubrir_entidades_valido() -> None:
    llm = FakeLLM('{"autores": ["Ada Lovelace"], "obras": [], "conceptos": ["máquina analítica"]}')
    resultado = descubrir_entidades("texto", llm)
    assert isinstance(resultado, EntidadesDescubiertas)
    assert resultado.autores == ("Ada Lovelace",)
    assert resultado.obras == ()
    assert resultado.conceptos == ("máquina analítica",)


def test_descubrir_entidades_acepta_code_fences() -> None:
    llm = FakeLLM('```json\n{"autores": ["Turing"], "obras": ["Computing"], "conceptos": []}\n```')
    resultado = descubrir_entidades("texto", llm)
    assert resultado.autores == ("Turing",)
    assert resultado.obras == ("Computing",)


def test_descubrir_entidades_json_invalido_lanza() -> None:
    llm = FakeLLM("esto no es json")
    with pytest.raises(ValueError):
        descubrir_entidades("texto", llm)


def test_descubrir_entidades_clave_ausente_lanza() -> None:
    llm = FakeLLM('{"autores": ["Ada"], "obras": []}')
    with pytest.raises(ValueError):
        descubrir_entidades("texto", llm)


def test_descubrir_entidades_valor_no_lista_lanza() -> None:
    llm = FakeLLM('{"autores": "Ada", "obras": [], "conceptos": []}')
    with pytest.raises(ValueError):
        descubrir_entidades("texto", llm)


def test_descubrir_entidades_string_vacio_lanza() -> None:
    llm = FakeLLM('{"autores": [""], "obras": [], "conceptos": []}')
    with pytest.raises(ValueError):
        descubrir_entidades("texto", llm)


def test_fusionar_entidades_idempotente_y_ordenada() -> None:
    primera = fusionar_entidades(["ada", "Ada"], ["BOB"])
    assert primera == ["Ada", "BOB"]
    segunda = fusionar_entidades(primera, ["Ada", "BOB"])
    assert segunda == ["Ada", "BOB"]


def test_fusionar_entidades_casefold_dedup() -> None:
    assert fusionar_entidades(["Alan Turing", "alan turing", "ALAN TURING"], []) == ["Alan Turing"]


def _cuerpo_crudo(texto: str) -> str:
    """Devuelve el contenido exacto tras la línea de cierre del frontmatter."""
    lineas = texto.splitlines(keepends=True)
    fin = next(
        indice
        for indice, linea in enumerate(lineas[1:], start=1)
        if linea.strip() == "---"
    )
    return "".join(lineas[fin + 1 :])


def _escribir_doc_md(ruta: Path, cuerpo: str = "Cuerpo original.\n") -> None:
    """Crea un .md mínimo con frontmatter válido."""
    contenido = (
        "---\n"
        "id: doc-prueba\n"
        "titulo: Doc Prueba\n"
        "tipo: fuente\n"
        "fecha_creacion: '2026-01-01T00:00:00+00:00'\n"
        "fecha_modificacion: '2026-01-01T00:00:00+00:00'\n"
        "fuentes:\n"
        "  - id: origen-pdf\n"
        "    tipo: pdf\n"
        "    archivo_original: origen.pdf\n"
        "---\n"
        f"{cuerpo}"
    )
    ruta.write_text(contenido, encoding="utf-8")


def test_inyectar_entidades_preserva_cuerpo_byte_a_byte(tmp_path: Path) -> None:
    ruta = tmp_path / "doc.md"
    cuerpo = "\nCuerpo exacto.\nCon segunda línea.\n"
    _escribir_doc_md(ruta, cuerpo=cuerpo)
    antes = ruta.read_text(encoding="utf-8")
    cuerpo_antes = _cuerpo_crudo(antes)

    detectadas = EntidadesDescubiertas(autores=("Ada Lovelace",), obras=(), conceptos=("cálculo",))
    resultado = inyectar_entidades(ruta, detectadas)

    assert resultado is True
    despues = ruta.read_text(encoding="utf-8")
    cuerpo_despues = _cuerpo_crudo(despues)
    assert cuerpo_despues == cuerpo_antes
    texto = ruta.read_text(encoding="utf-8")
    assert "entidades:" in texto
    assert "Ada Lovelace" in texto
    # no tocó fecha_modificacion ni hash_cuerpo (aunque YAML canónico use 'Z')
    doc_antes = DocumentoMetadata.desde_markdown(antes)
    doc_despues = DocumentoMetadata.desde_markdown(despues)
    assert doc_despues.fecha_modificacion == doc_antes.fecha_modificacion
    assert doc_despues.hash_cuerpo == doc_antes.hash_cuerpo


def test_inyectar_entidades_sin_novedades_no_reescribe(tmp_path: Path) -> None:
    ruta = tmp_path / "doc.md"
    _escribir_doc_md(ruta)
    # primera inyección
    detectadas = EntidadesDescubiertas(autores=("Ada Lovelace",), obras=(), conceptos=())
    assert inyectar_entidades(ruta, detectadas) is True
    bytes_despues = ruta.read_bytes()
    # segunda: nada nuevo
    assert inyectar_entidades(ruta, detectadas) is False
    assert ruta.read_bytes() == bytes_despues


def test_inyectar_entidades_sin_frontmatter_lanza(tmp_path: Path) -> None:
    ruta = tmp_path / "plano.md"
    ruta.write_text("solo texto sin frontmatter", encoding="utf-8")
    with pytest.raises(ValueError):
        inyectar_entidades(ruta, EntidadesDescubiertas((), (), ()))
