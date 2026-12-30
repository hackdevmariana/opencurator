"""Tests core de extracción de enlaces (oc scan).

Spec: openspec/changes/add-scan-command/specs/core-scan/spec.md
"""

from __future__ import annotations

from pathlib import Path

import pytest

from core.scan import extraer_enlaces


def test_wikilinks_alias_y_ancla_extraen_objetivo() -> None:
    texto = "Lee [[Charles Murray|Mur]] y [[Charles Murray#Notas]]."
    assert extraer_enlaces(texto) == ["Charles Murray", "Charles Murray"]


def test_wikilinks_descarta_paths_headers_bloques_y_extensiones() -> None:
    texto = (
        "[[folder/note.md]] [[#Sección]] [[^bloque]] ![[imagen.png]] "
        "[[nota.md]] [[archivo.pdf]] [[ruta/otra]]"
    )
    assert extraer_enlaces(texto) == []


def test_dolar_filtra_matematicas_y_acepta_entidad() -> None:
    texto = "Sea $x^2$, $\\alpha$, $2+2$ y $Murray Rothbard$ en $E=mc^2$."
    assert extraer_enlaces(texto) == ["Murray Rothbard"]


def test_dolar_excluye_display_math_y_un_caracter() -> None:
    texto = "$$x + y$$ y también $x$ y $$Murray$$ pero $OK$"
    # $OK$ tiene 2 chars y sin dígitos/símbolos prohibidos => válido
    assert extraer_enlaces(texto) == ["OK"]


def test_codigo_fenced_e_inline_excluido_pero_frontmatter_incluido() -> None:
    texto = """---
author: "[[Ada Lovelace]]"
---

Texto con [[Ada Lovelace]].

```python
x = "[[Ejemplo]]"
$NoDebeSalir$
```

Inline `[[Otro]]` y `$inline$` aquí.
"""
    assert extraer_enlaces(texto) == ["Ada Lovelace", "Ada Lovelace"]


def test_orden_de_aparicion_y_repeticiones() -> None:
    texto = "[[Beta]] $Alpha$ [[Beta]] [[Gamma]] $Alpha$"
    assert extraer_enlaces(texto) == ["Beta", "Alpha", "Beta", "Gamma", "Alpha"]


def test_wikilink_con_extension_conocida_se_descarta() -> None:
    texto = "![[diagrama.svg]] [[foto.JPEG]] [[doc.CSV]] [[Charles Murray]]"
    assert extraer_enlaces(texto) == ["Charles Murray"]


def test_dolar_con_digitos_guion_bajo_o_llaves_se_descarta() -> None:
    texto = "$a_1$ $COVID19$ ${x}$ $foo_bar$ $Ada Lovelace$"
    assert extraer_enlaces(texto) == ["Ada Lovelace"]


def test_seleccionar_archivos_poda_excluidas_y_ordena(tmp_path: Path) -> None:
    from core.scan import seleccionar_archivos

    (tmp_path / "10_docs").mkdir()
    (tmp_path / "10_docs" / "b.md").write_text("b", encoding="utf-8")
    (tmp_path / "10_docs" / "a.md").write_text("a", encoding="utf-8")
    (tmp_path / "_meta").mkdir()
    (tmp_path / "_meta" / "queue.md").write_text("x", encoding="utf-8")
    (tmp_path / "00_inbox" / "doc").mkdir(parents=True)
    (tmp_path / "00_inbox" / "doc" / "cap1.md").write_text("c", encoding="utf-8")
    (tmp_path / ".obsidian").mkdir()
    (tmp_path / ".obsidian" / "note.md").write_text("o", encoding="utf-8")
    (tmp_path / "raw").mkdir()
    (tmp_path / "raw" / "x.md").write_text("r", encoding="utf-8")
    (tmp_path / "notas" / "z").mkdir(parents=True)
    (tmp_path / "notas" / "z" / "n.md").write_text("n", encoding="utf-8")
    (tmp_path / "notas" / "img.png").write_text("bin", encoding="utf-8")

    rutas = seleccionar_archivos(tmp_path)
    rel = [ruta.relative_to(tmp_path).as_posix() for ruta in rutas]

    assert rel == ["10_docs/a.md", "10_docs/b.md", "notas/z/n.md"]


def test_seleccionar_archivos_path_explicito_excluido_se_honra(tmp_path: Path) -> None:
    from core.scan import seleccionar_archivos

    inbox = tmp_path / "00_inbox"
    (inbox / "cap").mkdir(parents=True)
    nota = inbox / "cap" / "nota.md"
    nota.write_text("contenido", encoding="utf-8")
    # _meta dentro de 00_inbox sí debe podarse durante el recorrido
    (inbox / "_meta").mkdir()
    (inbox / "_meta" / "oculto.md").write_text("x", encoding="utf-8")

    rutas = seleccionar_archivos(inbox)

    assert rutas == [nota]


def test_seleccionar_archivos_archivo_unico(tmp_path: Path) -> None:
    from core.scan import seleccionar_archivos

    ruta = tmp_path / "nota.md"
    ruta.write_text("hola", encoding="utf-8")
    assert seleccionar_archivos(ruta) == [ruta]


def test_seleccionar_archivos_rechaza_no_md_y_no_existente(tmp_path: Path) -> None:
    from core.scan import seleccionar_archivos

    txt = tmp_path / "nota.txt"
    txt.write_text("x", encoding="utf-8")
    with pytest.raises(ValueError, match="Markdown"):
        seleccionar_archivos(txt)
    with pytest.raises(FileNotFoundError):
        seleccionar_archivos(tmp_path / "nope.md")


def _escribir_perfil(tmp_path: Path, nombre: str, entidad: str, variantes=None) -> None:
    import yaml

    datos = {"entidad": entidad, "titulo": entidad, "estado": "pendiente_revision"}
    if variantes:
        datos["variantes"] = variantes
    ruta = tmp_path / "_meta" / "perfiles" / nombre
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(
        "---\n" + yaml.safe_dump(datos, sort_keys=False, allow_unicode=True) + "---\n\nCuerpo\n",
        encoding="utf-8",
    )


def _cola(tmp_path: Path, texto: str) -> None:
    ruta = tmp_path / "_meta" / "queue.md"
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(texto, encoding="utf-8")


def test_planificar_escaneo_deduplica_perfiles_cola_y_repeticiones(tmp_path: Path) -> None:
    from core.scan import planificar_escaneo

    _escribir_perfil(tmp_path, "ada-lovelace.md", "Ada Lovelace", ["Augusta Ada Byron"])
    _cola(
        tmp_path,
        "# Cola\n\n"
        "- [ ] [autor] Charles Murray\n"
        "- [x] [autor] Murray Rothbard — procesado: 2026-12-29 · borrador: _meta/queue_drafts/murray-rothbard.md\n",
    )
    (tmp_path / "10_docs").mkdir()
    (tmp_path / "10_docs" / "a.md").write_text(
        "[[Ada Lovelace]] [[Charles Murray]] [[Murray Rothbard]] [[Ludwig von Mises]] [[Ada Lovelace]]",
        encoding="utf-8",
    )
    (tmp_path / "10_docs" / "b.md").write_text("[[Ludwig von Mises]]", encoding="utf-8")

    r = planificar_escaneo(
        tmp_path,
        sorted((tmp_path / "10_docs").glob("*.md")),
        tipo="autor",
    )

    assert r.enlaces == 6
    assert r.unicas == 4
    assert r.curadas == 1      # Ada (perfil)
    assert r.en_cola == 2      # Charles pendiente + Murray procesado (terminal pero bloquea)
    assert r.nuevas == ("Ludwig von Mises",)
    assert r.unicas == r.curadas + r.en_cola + len(r.nuevas)


def test_planificar_escaneo_tipo_distinto_no_bloquea(tmp_path: Path) -> None:
    from core.scan import planificar_escaneo

    _cola(tmp_path, "# Cola\n\n- [ ] [concepto] Entropía\n")
    (tmp_path / "n.md").write_text("[[Entropía]]", encoding="utf-8")

    r = planificar_escaneo(tmp_path, [tmp_path / "n.md"], tipo="autor")

    assert r.en_cola == 0
    assert r.nuevas == ("Entropía",)


def test_planificar_escaneo_terminal_no_se_reencola(tmp_path: Path) -> None:
    from core.scan import planificar_escaneo

    _cola(
        tmp_path,
        "- [x] [autor] Ada Lovelace — estado: ya_existe · procesado: 2026-12-29\n",
    )
    (tmp_path / "n.md").write_text("[[Ada Lovelace]]", encoding="utf-8")

    r = planificar_escaneo(tmp_path, [tmp_path / "n.md"], tipo="autor")

    assert r.nuevas == ()
    assert r.en_cola == 1


def test_planificar_escaneo_archivo_ilegible_no_aborta(tmp_path: Path) -> None:
    from core.scan import planificar_escaneo

    malo = tmp_path / "malo.md"
    malo.write_bytes(b"\xff\xfe")
    bueno = tmp_path / "bueno.md"
    bueno.write_text("[[Ada Lovelace]]", encoding="utf-8")

    r = planificar_escaneo(tmp_path, [malo, bueno], tipo="autor")

    assert r.archivos_fallidos == 1
    assert r.archivos_leidos == 1
    assert r.nuevas == ("Ada Lovelace",)
    assert any("malo.md" in a for a in r.avisos)
