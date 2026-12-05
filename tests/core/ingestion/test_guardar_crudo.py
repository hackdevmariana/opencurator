"""Tests for guardar_crudo.

Spec: openspec/changes/add-ingestion-core/specs/core-ingestion/spec.md
"""

import re

from core.ingestion.assembler import guardar_crudo
from schemas.documento import DocumentoMetadata

HASH_PATTERN = r"^sha256:[a-f0-9]{64}$"


def test_writes_markdown_file_and_returns_matching_hash(tmp_path):
    texto = "# Hola\n\nContenido crudo de la fuente."
    resultado = guardar_crudo(texto, str(tmp_path / "raw"))

    assert resultado == DocumentoMetadata.calcular_hash(texto)
    hexdigest = resultado.split(":", 1)[1]
    destino = tmp_path / "raw" / f"{hexdigest}.md"
    assert destino.exists()
    assert destino.read_text(encoding="utf-8") == texto


def test_missing_directory_is_created(tmp_path):
    destino_dir = tmp_path / "a" / "b" / "raw"
    assert not destino_dir.exists()
    guardar_crudo("texto", str(destino_dir))
    assert destino_dir.is_dir()


def test_same_content_is_idempotent_and_not_overwritten(tmp_path):
    texto = "mismo contenido"
    hash1 = guardar_crudo(texto, str(tmp_path))
    archivo = tmp_path / f"{hash1.split(':', 1)[1]}.md"

    # Si la segunda llamada intentase escribir, fallaría con PermissionError.
    archivo.chmod(0o444)
    try:
        hash2 = guardar_crudo(texto, str(tmp_path))
        assert hash2 == hash1
        assert archivo.read_text(encoding="utf-8") == texto
    finally:
        archivo.chmod(0o644)


def test_returned_hash_has_valid_format(tmp_path):
    assert re.match(HASH_PATTERN, guardar_crudo("texto", str(tmp_path)))
