"""Tests for profile packaging (pure core, file I/O designated).

Spec: openspec/changes/2026-12-14-add-profile-packaging/specs/core-generation/spec.md
"""

from __future__ import annotations

import io
import json
import tarfile
from pathlib import Path

import pytest

from core.generation.packaging import (
    desempaquetar_perfiles,
    empaquetar_perfiles,
    sin_referencias,
)


def _perfil(
    entidad: str = "Ludwig von Mises",
    variantes: list[str] | None = None,
    obras: list[dict] | None = None,
    referencias: str = "- [Doc](../../10_docs/doc.md) · 1 mención\n",
    resumen: str = "Resumen.",
) -> str:
    lineas = [
        "---",
        f"entidad: {entidad}",
        "generado: '2026-01-01T00:00:00Z'",
    ]
    if variantes:
        lineas.append("variantes:")
        for v in variantes:
            lineas.append(f"  - {v}")
    lineas.append("obras:")
    for obra in obras or []:
        lineas.append(f"  - titulo: {obra['titulo']}")
        lineas.append(f"    origen: {obra.get('origen', 'manual')}")
    lineas.append("---")
    lineas.append("")
    lineas.append(f"# Perfil: {entidad}")
    lineas.append("")
    lineas.append("## Resumen")
    lineas.append("")
    lineas.append(resumen)
    lineas.append("")
    lineas.append("## Ideas clave / Contribuciones")
    lineas.append("")
    lineas.append("Una idea.")
    lineas.append("")
    lineas.append("## Obras mencionadas")
    lineas.append("")
    lineas.append("- Una obra.")
    lineas.append("")
    lineas.append("## Referencias")
    lineas.append("")
    lineas.append(referencias.rstrip("\n"))
    lineas.append("")
    return "\n".join(lineas)


def _escribir(ruta: Path, contenido: str) -> Path:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(contenido, encoding="utf-8")
    return ruta


def test_empaquetar_genera_manifest_y_perfiles(tmp_path):
    a = _escribir(tmp_path / "perfiles" / "mises.md", _perfil())
    b = _escribir(
        tmp_path / "perfiles" / "rothbard.md",
        _perfil("Murray Rothbard", variantes=["Rothbard"]),
    )
    salida = tmp_path / "out" / "perfiles.tar.gz"

    resultado = empaquetar_perfiles([a, b], salida, strip_refs=False)

    assert resultado.ruta == salida
    assert resultado.perfiles == 2
    assert resultado.strip_refs is False
    with tarfile.open(salida, "r:gz") as tar:
        nombres = sorted(m.name for m in tar.getmembers())
        assert nombres == ["manifest.json", "mises.md", "rothbard.md"]
        manifest = json.loads(tar.extractfile("manifest.json").read())
    assert manifest["formato"] == "opencurator-perfiles"
    assert manifest["version"] == 1
    assert manifest["fecha_creacion"]
    assert manifest["perfiles"] == [
        {"archivo": "mises.md", "entidad": "Ludwig von Mises"},
        {"archivo": "rothbard.md", "entidad": "Murray Rothbard"},
    ]


def test_strip_refs_vacia_solo_referencias(tmp_path):
    original = _perfil()
    a = _escribir(tmp_path / "mises.md", original)
    salida = tmp_path / "perfiles.tar.gz"

    empaquetar_perfiles([a], salida, strip_refs=True)

    with tarfile.open(salida, "r:gz") as tar:
        empaquetado = tar.extractfile("mises.md").read().decode("utf-8")

    assert "## Resumen\n\nResumen." in empaquetado
    assert "## Ideas clave / Contribuciones" in empaquetado
    assert "## Obras mencionadas" in empaquetado
    assert (
        "## Referencias\n\n_(Las referencias se generarán al ejecutar oc "
        "enrich-profiles en esta wiki)_\n" in empaquetado
    )
    assert "../../10_docs/doc.md" not in empaquetado
    # source intact
    assert a.read_text(encoding="utf-8") == original


def test_sin_referencias_deja_texto_sin_seccion_intacto():
    texto = "---\nentidad: X\n---\n\n# Perfil: X\n\n## Resumen\n\nR.\n"
    assert sin_referencias(texto) == texto


def test_empaquetar_crea_directorio_padre(tmp_path):
    a = _escribir(tmp_path / "mises.md", _perfil())
    salida = tmp_path / "anidado" / "profundo" / "perfiles.tar.gz"
    empaquetar_perfiles([a], salida, strip_refs=False)
    assert salida.exists()


def test_desempaquetar_escribe_nuevos_byte_a_byte(tmp_path):
    a = _escribir(tmp_path / "src" / "mises.md", _perfil())
    paquete = tmp_path / "p.tar.gz"
    empaquetar_perfiles([a], paquete, strip_refs=False)
    destino = tmp_path / "dest"

    resultado = desempaquetar_perfiles(paquete, destino)

    assert resultado.nuevos == ("mises.md",)
    assert resultado.fusionados == ()
    assert (destino / "mises.md").read_bytes() == a.read_bytes()


def test_desempaquetar_mergea_variantes_y_obras_y_conserva_cuerpo(tmp_path):
    local = _perfil(
        entidad="Ludwig von Mises",
        variantes=["Mises"],
        obras=[{"titulo": "Human Action", "origen": "manual"}],
        referencias="- [Local](../../10_docs/local.md) · 2 menciones\n",
        resumen="Resumen local curado.",
    )
    entrante = _perfil(
        entidad="Ludwig von Mises",
        variantes=["Mises", "Ludwig Heinrich Edler von Mises"],
        obras=[
            {"titulo": "Human Action", "origen": "ia"},
            {"titulo": "Theory and History", "origen": "ia"},
        ],
        referencias="- [Ajena](../../10_docs/ajena.md) · 1 mención\n",
        resumen="Resumen entrante.",
    )
    destino = tmp_path / "dest"
    _escribir(destino / "mises.md", local)
    a = _escribir(tmp_path / "src" / "mises.md", entrante)
    paquete = tmp_path / "p.tar.gz"
    empaquetar_perfiles([a], paquete, strip_refs=False)

    resultado = desempaquetar_perfiles(paquete, destino)

    assert resultado.fusionados == ("mises.md",)
    final = (destino / "mises.md").read_text(encoding="utf-8")
    # body local preserved
    assert "Resumen local curado." in final
    assert "- [Local](../../10_docs/local.md) · 2 menciones" in final
    # incoming refs NOT imported
    assert "Ajena" not in final
    assert "Resumen entrante." not in final
    # variantes merged, local wins
    assert "- Mises" in final
    assert "Ludwig Heinrich Edler von Mises" in final
    # obras union, local wins
    assert final.count("titulo: Human Action") == 1
    assert "origen: manual" in final
    assert "titulo: Theory and History" in final


def test_desempaquetar_no_reescribe_identico(tmp_path):
    contenido = _perfil()
    destino = tmp_path / "dest"
    ruta = _escribir(destino / "mises.md", contenido)
    a = _escribir(tmp_path / "src" / "mises.md", contenido)
    paquete = tmp_path / "p.tar.gz"
    empaquetar_perfiles([a], paquete, strip_refs=False)
    antes = ruta.stat().st_mtime_ns

    resultado = desempaquetar_perfiles(paquete, destino)

    assert resultado.sin_cambios == ("mises.md",)
    assert resultado.nuevos == ()
    assert resultado.fusionados == ()
    assert ruta.stat().st_mtime_ns == antes


def test_rechaza_tar_slip(tmp_path):
    destino = tmp_path / "dest"
    destino.mkdir()
    paquete = tmp_path / "malo.tar.gz"
    manifest = json.dumps(
        {
            "formato": "opencurator-perfiles",
            "version": 1,
            "fecha_creacion": "2026-01-01T00:00:00Z",
            "perfiles": [{"archivo": "mises.md", "entidad": "Mises"}],
        }
    ).encode()
    with tarfile.open(paquete, "w:gz") as tar:
        info = tarfile.TarInfo("manifest.json")
        info.size = len(manifest)
        tar.addfile(info, io.BytesIO(manifest))
        malo = tarfile.TarInfo("../evil.md")
        datos = b"pwned"
        malo.size = len(datos)
        tar.addfile(malo, io.BytesIO(datos))

    with pytest.raises(ValueError):
        desempaquetar_perfiles(paquete, destino)
    assert not (tmp_path / "evil.md").exists()


def test_rechaza_manifest_ausente(tmp_path):
    destino = tmp_path / "dest"
    paquete = tmp_path / "malo.tar.gz"
    with tarfile.open(paquete, "w:gz") as tar:
        datos = b"---\nentidad: X\n---\n\n# Perfil: X\n"
        info = tarfile.TarInfo("x.md")
        info.size = len(datos)
        tar.addfile(info, io.BytesIO(datos))

    with pytest.raises(ValueError, match="manifest.json"):
        desempaquetar_perfiles(paquete, destino)
