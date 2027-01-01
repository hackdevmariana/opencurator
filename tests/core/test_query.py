"""Tests for ``core.query``.

Spec: openspec/changes/add-mcp-server/specs/core-query/spec.md
Spec: openspec/changes/add-search-stats/specs/core-query/spec.md
Spec: openspec/changes/add-note-command/specs/core-query/spec.md
Spec: openspec/changes/add-review-works/specs/core-query/spec.md
Spec: openspec/changes/2026-12-09-add-detect-candidates/specs/core-query/spec.md
"""

from dataclasses import FrozenInstanceError
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from core.generation.glossary import (
    EntradaGlosario,
    PLACEHOLDER,
    renderizar_markdown,
)
from core.generation.profile import renderizar_markdown as renderizar_perfil
from core.ingestion.assembler import ensamblar_documento
from core.query import (
    Estadisticas,
    GlosarioEstadisticas,
    ObraResumen,
    ReferenciaEntrante,
    ResumenBorrado,
    actualizar_vigencia,
    añadir_nota,
    añadir_relacion,
    buscar_documentos,
    detectar_candidatos,
    documentos_vencidos,
    eliminar_documento,
    estadisticas,
    leer_documento,
    leer_glosario,
    leer_metadatos,
    leer_notas,
    leer_perfil,
    leer_relaciones,
    listar_documentos,
    listar_obras_por_autor,
    referencias_entrantes,
    rutas_documentos,
    vigencia_caducada,
)
from schemas.documento import DependenciaDocumento, DocumentoMetadata
from schemas.relacion import TIPOS_RELACION
from schemas.revision import VigenciaMetadata


def _escribir_doc(
    directorio: Path,
    titulo: str,
    cuerpo: str = "Cuerpo del documento.",
    tipo: str = "fuente",
    doc_id: str | None = None,
    nombre_archivo: str | None = None,
    tags=None,
    conceptos=None,
    autor=None,
    estado: str = "borrador",
    fuente=None,
) -> Path:
    propuestos = {
        "titulo": titulo,
        "tags": tags or [],
        "conceptos": conceptos or [],
        "resumen": "Resumen.",
    }
    if autor:
        propuestos["autor"] = autor
    doc = ensamblar_documento(
        cuerpo,
        propuestos,
        fuente
        or {
            "id": "fuente-origen",
            "tipo": "pdf",
            "archivo_original": "origen.pdf",
        },
        tipo_documento=tipo,
    )
    if doc_id is not None:
        doc.id = doc_id
    doc.revision.estado = estado
    nombre = nombre_archivo or f"{doc.id}.md"
    destino = directorio / nombre
    destino.write_text(doc.to_markdown(cuerpo), encoding="utf-8")
    return destino


@pytest.fixture
def proyecto(tmp_path: Path) -> Path:
    (tmp_path / "00_inbox").mkdir()
    (tmp_path / "10_docs").mkdir()
    (tmp_path / "_meta").mkdir()
    return tmp_path


def test_rutas_documentos_falla_sin_directorios(tmp_path: Path):
    with pytest.raises(FileNotFoundError, match="oc init"):
        rutas_documentos(tmp_path)


def test_listar_documentos_ordena_y_omite_invalidos(proyecto: Path):
    _escribir_doc(proyecto / "00_inbox", "Beta", doc_id="b-doc")
    _escribir_doc(proyecto / "10_docs", "Alfa", doc_id="a-doc")
    (proyecto / "00_inbox" / "roto.md").write_text("sin frontmatter\n")

    resumenes = listar_documentos(proyecto)

    assert [r.id for r in resumenes] == ["a-doc", "b-doc"]
    assert resumenes[0].titulo == "Alfa"
    assert resumenes[0].ruta_relativa == "10_docs/a-doc.md"
    assert resumenes[0].estado_revision == "borrador"


def test_listar_documentos_filtra_por_tipo(proyecto: Path):
    _escribir_doc(proyecto / "00_inbox", "Fuente", tipo="fuente")
    _escribir_doc(proyecto / "10_docs", "Nota", tipo="sintesis")

    resumenes = listar_documentos(proyecto, tipo="fuente")

    assert len(resumenes) == 1
    assert resumenes[0].tipo == "fuente"
    assert resumenes[0].id != ""


def test_leer_documento_resuelve_por_id_y_por_stem(proyecto: Path):
    _escribir_doc(
        proyecto / "00_inbox",
        "Mi documento",
        cuerpo="Cuerpo completo.",
        doc_id="mi-doc",
        nombre_archivo="otro-nombre.md",
    )

    por_id, cuerpo_id = leer_documento(proyecto, "mi-doc")
    por_stem, cuerpo_stem = leer_documento(proyecto, "otro-nombre")

    assert por_id.id == "mi-doc"
    assert por_stem.id == "mi-doc"
    assert por_id.titulo == por_stem.titulo
    assert "Cuerpo completo." in cuerpo_id
    assert cuerpo_id == cuerpo_stem


def test_leer_documento_inexistente(proyecto: Path):
    _escribir_doc(proyecto / "00_inbox", "Existe", doc_id="existe")

    with pytest.raises(FileNotFoundError, match="no-existe"):
        leer_documento(proyecto, "no-existe")


def test_leer_metadatos(proyecto: Path):
    _escribir_doc(proyecto / "00_inbox", "Mi documento", doc_id="mi-doc")

    meta = leer_metadatos(proyecto, "mi-doc")

    assert isinstance(meta, DocumentoMetadata)
    assert meta.id == "mi-doc"


def test_buscar_documentos_insensible_a_tildes(proyecto: Path):
    _escribir_doc(
        proyecto / "00_inbox",
        "Praxeologia",
        cuerpo="La acción humana es el punto de partida.",
        doc_id="mises",
    )
    _escribir_doc(
        proyecto / "00_inbox",
        "Otro",
        cuerpo="Nada relevante aquí.",
        doc_id="otro",
    )

    resultados = buscar_documentos(proyecto, "accion")

    assert len(resultados) == 1
    assert resultados[0].id == "mises"
    assert "acción" in resultados[0].snippet.lower() or "accion" in resultados[0].snippet.lower()


def test_buscar_documentos_por_campo(proyecto: Path):
    _escribir_doc(
        proyecto / "00_inbox",
        "Doc tags",
        doc_id="con-tag",
        tags=["praxeologia", "economia"],
    )
    _escribir_doc(proyecto / "00_inbox", "Doc sin", doc_id="sin-tag", tags=["otro"])

    resultados = buscar_documentos(proyecto, "praxeologia", campo="tags")

    assert [r.id for r in resultados] == ["con-tag"]


def test_buscar_documentos_campo_invalido(proyecto: Path):
    _escribir_doc(proyecto / "00_inbox", "Doc", doc_id="doc")

    with pytest.raises(ValueError, match="Campo de búsqueda inválido"):
        buscar_documentos(proyecto, "x", campo="titulo")


def test_leer_glosario_asocia_titulo_por_slug(proyecto: Path):
    from datetime import datetime, timezone
    from core.generation.glossary import EntradaGlosario

    entradas = [
        EntradaGlosario(
            clave="accion-humana",
            termino="Acción humana",
            variantes=[],
            referencias=[],
            definicion="Concepto central de la praxeología.",
        )
    ]
    (proyecto / "_meta" / "glosario.md").write_text(
        renderizar_markdown(entradas, generado_en=datetime(2026, 1, 1, tzinfo=timezone.utc)),
        encoding="utf-8",
    )

    glosario = leer_glosario(proyecto)

    assert len(glosario) == 1
    assert glosario[0].termino == "Acción humana"
    assert glosario[0].clave == "accion-humana"
    assert "praxeología" in (glosario[0].definicion or "")


def test_leer_glosario_falta(proyecto: Path):
    with pytest.raises(FileNotFoundError, match="glosario"):
        leer_glosario(proyecto)


def test_leer_perfil_devuelve_contenido_o_none(proyecto: Path):
    perfiles = proyecto / "_meta" / "perfiles"
    perfiles.mkdir(parents=True)
    contenido = "# Ludwig von Mises\n\nPerfil.\n"
    (perfiles / "ludwig-von-mises.md").write_text(contenido, encoding="utf-8")

    assert leer_perfil(proyecto, "Ludwig von Mises") == contenido
    assert leer_perfil(proyecto, "Otra") is None


def test_leer_perfil_resuelve_variante_de_nombre(proyecto: Path):
    perfiles = proyecto / "_meta" / "perfiles"
    perfiles.mkdir(parents=True)
    contenido = "---\nentidad: Murray N. Rothbard\n---\n\n# Perfil\n"
    (perfiles / "murray-n-rothbard.md").write_text(contenido, encoding="utf-8")

    assert leer_perfil(proyecto, "Murray Rothbard") == contenido


def test_leer_perfil_slug_exacto_tiene_prioridad(proyecto: Path, monkeypatch):
    perfiles = proyecto / "_meta" / "perfiles"
    perfiles.mkdir(parents=True)
    exacto = "---\nentidad: Distinta\n---\n\n# Exacto\n"
    variante = "---\nentidad: Murray Rothbard\n---\n\n# Variante\n"
    (perfiles / "murray-rothbard.md").write_text(exacto, encoding="utf-8")
    (perfiles / "murray-n-rothbard.md").write_text(variante, encoding="utf-8")

    def _no_escanear(*args, **kwargs):
        raise AssertionError("no debería recorrer directorios cuando el slug exacto existe")

    monkeypatch.setattr(Path, "glob", _no_escanear)
    monkeypatch.setattr(Path, "iterdir", _no_escanear)

    assert leer_perfil(proyecto, "Murray Rothbard") == exacto


def _escribir_glosario(proyecto: Path, cantidad: int = 4, placeholder: int = 1) -> Path:
    entradas = [
        EntradaGlosario(
            clave=f"termino-{indice}",
            termino=f"Término {indice}",
            variantes=[],
            referencias=[],
            definicion=(
                PLACEHOLDER
                if indice == placeholder
                else f"Definición {indice} con texto suficiente."
            ),
        )
        for indice in range(1, cantidad + 1)
    ]
    destino = proyecto / "_meta" / "glosario.md"
    destino.write_text(
        renderizar_markdown(
            entradas, generado_en=datetime(2026, 1, 1, tzinfo=timezone.utc)
        ),
        encoding="utf-8",
    )
    return destino


def test_estadisticas_agrega_documentos_glosario_y_perfiles(proyecto: Path):
    _escribir_doc(
        proyecto / "00_inbox",
        "Primero",
        doc_id="a-doc",
        nombre_archivo="aa-primero.md",
        autor=["Murray N. Rothbard", "Ludwig von Mises"],
        tags=["economia", "praxeologia"],
        conceptos=["accion-humana", "metodo"],
        tipo="fuente",
    )
    _escribir_doc(
        proyecto / "00_inbox",
        "Segundo",
        doc_id="b-doc",
        nombre_archivo="bb-segundo.md",
        autor=["Murray N. Rothbard", "Ludwig von Mises"],
        tags=["economia"],
        conceptos=["accion-humana"],
        tipo="fuente",
        estado="pendiente_revision",
    )
    _escribir_doc(
        proyecto / "10_docs",
        "Tercero",
        doc_id="c-doc",
        nombre_archivo="cc-tercero.md",
        autor=["Murray Rothbard"],
        tags=["metodo"],
        conceptos=["metodo"],
        tipo="sintesis",
    )
    _escribir_glosario(proyecto)
    perfiles = proyecto / "_meta" / "perfiles"
    perfiles.mkdir()
    (perfiles / "murray-rothbard.md").write_text("# Perfil\n", encoding="utf-8")

    stats = estadisticas(proyecto)

    assert isinstance(stats, Estadisticas)
    assert stats.total == 3
    assert stats.por_directorio == {"00_inbox": 2, "10_docs": 1}
    assert stats.por_estado == {"borrador": 2, "pendiente_revision": 1}
    assert stats.por_tipo == {"fuente": 2, "sintesis": 1}
    assert stats.autores == (("Murray N. Rothbard", 3), ("Ludwig von Mises", 2))
    assert stats.conceptos == (("accion-humana", 2), ("metodo", 2))
    assert stats.tags == (("economia", 2), ("metodo", 1), ("praxeologia", 1))
    assert stats.glosario == GlosarioEstadisticas(
        total_terminos=4, definiciones_placeholder=1
    )
    assert stats.perfiles == 1
    assert estadisticas(proyecto) == stats


def test_estadisticas_etiqueta_autor_en_empate_sigue_orden_de_rutas(proyecto: Path):
    _escribir_doc(
        proyecto / "00_inbox",
        "Primero",
        doc_id="aa-primero",
        nombre_archivo="aa-primero.md",
        autor=["Murray Rothbard"],
    )
    _escribir_doc(
        proyecto / "00_inbox",
        "Segundo",
        doc_id="bb-segundo",
        nombre_archivo="bb-segundo.md",
        autor=["Murray N. Rothbard"],
    )

    assert estadisticas(proyecto).autores == (("Murray Rothbard", 2),)


def test_estadisticas_tolera_glosario_y_perfiles_ausentes(proyecto: Path):
    _escribir_doc(proyecto / "00_inbox", "Único", doc_id="unico")

    stats = estadisticas(proyecto)

    assert stats.glosario is None
    assert stats.perfiles == 0
    assert stats.total == 1


def test_estadisticas_falla_sin_proyecto(tmp_path: Path):
    with pytest.raises(FileNotFoundError, match="oc init"):
        estadisticas(tmp_path)


# --- Notas -----------------------------------------------------------------


def test_anadir_nota_agrega_y_preserva_el_cuerpo(proyecto: Path):
    ruta = _escribir_doc(
        proyecto / "00_inbox", "Mi documento", doc_id="mi-doc"
    )
    _, cuerpo_antes = leer_documento(proyecto, "mi-doc")

    añadir_nota(proyecto, "mi-doc", "revisar página 12")

    doc, cuerpo_despues = leer_documento(proyecto, "mi-doc")
    assert cuerpo_despues == cuerpo_antes
    assert len(doc.notas) == 1
    assert doc.notas[0].contenido == "revisar página 12"
    assert doc.notas[0].fecha.endswith("+00:00")
    assert ruta.read_text(encoding="utf-8").startswith("---")


def test_anadir_nota_doc_desconocido(proyecto: Path):
    with pytest.raises(FileNotFoundError, match="No existe el documento"):
        añadir_nota(proyecto, "inexistente", "algo")


def test_anadir_nota_contenido_vacio_no_modifica(proyecto: Path):
    ruta = _escribir_doc(proyecto / "00_inbox", "Mi documento", doc_id="mi-doc")
    antes = ruta.read_text(encoding="utf-8")

    with pytest.raises(ValueError, match="vacío"):
        añadir_nota(proyecto, "mi-doc", "   ")

    assert ruta.read_text(encoding="utf-8") == antes


def test_leer_notas_devuelve_orden_y_lista_vacia(proyecto: Path):
    _escribir_doc(proyecto / "00_inbox", "Mi documento", doc_id="mi-doc")

    assert leer_notas(proyecto, "mi-doc") == []

    añadir_nota(proyecto, "mi-doc", "primera")
    añadir_nota(proyecto, "mi-doc", "segunda")

    assert [nota.contenido for nota in leer_notas(proyecto, "mi-doc")] == [
        "primera",
        "segunda",
    ]


def test_buscar_documentos_encuentra_contenido_de_nota(proyecto: Path):
    _escribir_doc(
        proyecto / "00_inbox",
        "Mi documento",
        cuerpo="Sin coincidencia.",
        doc_id="mi-doc",
    )
    añadir_nota(proyecto, "mi-doc", "obiter dictum")

    resultados = buscar_documentos(proyecto, "obiter dictum")

    assert [resultado.id for resultado in resultados] == ["mi-doc"]
    assert "obiter dictum" in resultados[0].snippet


def test_estadisticas_cuenta_notas(proyecto: Path):
    _escribir_doc(proyecto / "00_inbox", "Alfa", doc_id="alfa")
    _escribir_doc(proyecto / "10_docs", "Beta", doc_id="beta")
    añadir_nota(proyecto, "alfa", "una")
    añadir_nota(proyecto, "beta", "dos")
    añadir_nota(proyecto, "beta", "tres")

    assert estadisticas(proyecto).notas_totales == 3


# --- Review works ----------------------------------------------------------


def _escribir_obras_mixtas(proyecto: Path) -> None:
    """2 documentos de Mises, 1 de Hoppe y 1 sin autor."""
    _escribir_doc(
        proyecto / "00_inbox",
        "La acción humana",
        doc_id="mises-1",
        nombre_archivo="mises-1.md",
        autor=["Ludwig von Mises"],
    )
    _escribir_doc(
        proyecto / "00_inbox",
        "Burocracia",
        doc_id="mises-2",
        nombre_archivo="mises-2.md",
        autor=["Ludwig Mises"],
    )
    _escribir_doc(
        proyecto / "10_docs",
        "Democracia",
        doc_id="hoppe-1",
        nombre_archivo="hoppe-1.md",
        autor=["Hans-Hermann Hoppe"],
    )
    _escribir_doc(
        proyecto / "10_docs",
        "Anónimo",
        doc_id="sin-autor",
        nombre_archivo="sin-autor.md",
    )


def test_listar_obras_por_autor_agrupa_por_autor_normalizado(proyecto: Path):
    _escribir_obras_mixtas(proyecto)

    grupos = listar_obras_por_autor(proyecto)

    assert set(grupos) == {
        "ludwig mises",
        "hans-hermann hoppe",
        "desconocido",
    }
    mises = grupos["ludwig mises"]
    assert [obra.id for obra in mises] == ["mises-2", "mises-1"]
    assert [obra.autor_original for obra in mises] == [
        "Ludwig Mises",
        "Ludwig von Mises",
    ]
    assert mises[1].ruta == proyecto / "00_inbox" / "mises-1.md"

    hoppe = grupos["hans-hermann hoppe"]
    assert [obra.id for obra in hoppe] == ["hoppe-1"]

    sin_autor = grupos["desconocido"]
    assert [obra.id for obra in sin_autor] == ["sin-autor"]
    assert sin_autor[0].autor_original is None
    assert all(isinstance(obra, ObraResumen) for obras in grupos.values() for obra in obras)


def test_obra_resumen_es_inmutable(proyecto: Path):
    _escribir_obras_mixtas(proyecto)
    obra = listar_obras_por_autor(proyecto)["ludwig mises"][0]

    with pytest.raises(FrozenInstanceError):
        obra.titulo = "otro"  # type: ignore[misc]


def test_listar_obras_por_autor_ordena_de_forma_determinista(proyecto: Path):
    _escribir_doc(
        proyecto / "00_inbox",
        "Zeta",
        doc_id="b-doc",
        nombre_archivo="b-doc.md",
        autor=["Segundo Autor"],
    )
    _escribir_doc(
        proyecto / "00_inbox",
        "alfa",
        doc_id="a-doc",
        nombre_archivo="a-doc.md",
        autor=["Segundo Autor"],
    )
    _escribir_doc(
        proyecto / "10_docs",
        "Primera",
        doc_id="c-doc",
        nombre_archivo="c-doc.md",
        autor=["Primer Autor"],
    )

    grupos = listar_obras_por_autor(proyecto)

    assert list(grupos) == ["primer autor", "segundo autor"]
    assert [obra.titulo for obra in grupos["segundo autor"]] == ["alfa", "Zeta"]
    assert listar_obras_por_autor(proyecto) == grupos


def test_listar_obras_por_autor_multi_autor(proyecto: Path):
    _escribir_doc(
        proyecto / "00_inbox",
        "Camino de servidumbre",
        doc_id="camino",
        nombre_archivo="camino.md",
        autor=["Friedrich A. Hayek", "Ludwig von Mises"],
    )
    _escribir_doc(
        proyecto / "00_inbox",
        "Variantes",
        doc_id="variantes",
        nombre_archivo="variantes.md",
        autor=["Ludwig von Mises", "Ludwig Mises"],
    )

    grupos = listar_obras_por_autor(proyecto)

    assert [obra.id for obra in grupos["friedrich hayek"]] == ["camino"]
    assert [obra.id for obra in grupos["ludwig mises"]] == ["camino", "variantes"]
    assert grupos["friedrich hayek"][0].autor_original == "Friedrich A. Hayek"
    assert grupos["ludwig mises"][0].autor_original == "Ludwig von Mises"


def test_listar_obras_por_autor_omite_invalidos_y_tolera_autor_vacio(proyecto: Path):
    _escribir_doc(
        proyecto / "00_inbox",
        "Válido",
        doc_id="valido",
        autor=["Murray N. Rothbard"],
    )
    _escribir_doc(
        proyecto / "00_inbox",
        "Autor vacío",
        doc_id="vacio",
        autor=["A."],
    )
    (proyecto / "00_inbox" / "roto.md").write_text("sin frontmatter\n")

    grupos = listar_obras_por_autor(proyecto)

    assert set(grupos) == {"murray rothbard", "desconocido"}
    assert [obra.id for obra in grupos["desconocido"]] == ["vacio"]


def test_listar_obras_por_autor_falla_sin_proyecto(tmp_path: Path):
    with pytest.raises(FileNotFoundError, match="oc init"):
        listar_obras_por_autor(tmp_path)


# --- Relaciones -------------------------------------------------------------


def test_anadir_relacion_agrega_y_preserva_el_cuerpo(proyecto: Path):
    ruta = _escribir_doc(proyecto / "00_inbox", "Origen", doc_id="origen")
    _escribir_doc(proyecto / "10_docs", "Destino", doc_id="destino")
    _, cuerpo_antes = leer_documento(proyecto, "origen")

    assert añadir_relacion(
        proyecto, "origen", "destino", "apoya", "coincide en el cap. 3"
    )

    doc, cuerpo_despues = leer_documento(proyecto, "origen")
    assert cuerpo_despues == cuerpo_antes
    assert ruta.read_text(encoding="utf-8").startswith("---")
    assert len(doc.relaciones) == 1
    relacion = doc.relaciones[0]
    assert relacion.destino == "destino"
    assert relacion.tipo == "apoya"
    assert relacion.nota == "coincide en el cap. 3"
    assert relacion.origen == "manual"
    assert relacion.estado == "verificado"


def test_anadir_relacion_guarda_el_id_resuelto_por_stem(proyecto: Path):
    _escribir_doc(
        proyecto / "00_inbox", "Origen", doc_id="origen", nombre_archivo="otro-nombre.md"
    )
    _escribir_doc(proyecto / "10_docs", "Destino", doc_id="destino", nombre_archivo="d.md")

    assert añadir_relacion(proyecto, "otro-nombre", "d", "cita")

    assert leer_relaciones(proyecto, "origen")[0].destino == "destino"


def test_anadir_relacion_destino_inexistente_no_modifica(proyecto: Path):
    ruta = _escribir_doc(proyecto / "00_inbox", "Origen", doc_id="origen")
    antes = ruta.read_text(encoding="utf-8")

    with pytest.raises(FileNotFoundError, match="No existe el documento"):
        añadir_relacion(proyecto, "origen", "inexistente", "apoya")

    assert ruta.read_text(encoding="utf-8") == antes


def test_anadir_relacion_auto_relacion_falla(proyecto: Path):
    ruta = _escribir_doc(proyecto / "00_inbox", "Origen", doc_id="origen")
    antes = ruta.read_text(encoding="utf-8")

    with pytest.raises(ValueError, match="consigo mismo"):
        añadir_relacion(proyecto, "origen", "origen", "apoya")

    assert ruta.read_text(encoding="utf-8") == antes


def test_anadir_relacion_tipo_invalido_falla_listando_permitidos(proyecto: Path):
    ruta = _escribir_doc(proyecto / "00_inbox", "Origen", doc_id="origen")
    _escribir_doc(proyecto / "10_docs", "Destino", doc_id="destino")
    antes = ruta.read_text(encoding="utf-8")

    with pytest.raises(ValueError) as exc:
        añadir_relacion(proyecto, "origen", "destino", "relacionado_con")

    for permitido in TIPOS_RELACION:
        assert permitido in str(exc.value)
    assert ruta.read_text(encoding="utf-8") == antes


def test_anadir_relacion_duplicada_no_escribe(proyecto: Path):
    ruta = _escribir_doc(proyecto / "00_inbox", "Origen", doc_id="origen")
    _escribir_doc(proyecto / "10_docs", "Destino", doc_id="destino")

    assert añadir_relacion(proyecto, "origen", "destino", "apoya")
    antes = ruta.read_text(encoding="utf-8")

    assert añadir_relacion(proyecto, "origen", "destino", "apoya", "otra nota") is False

    assert ruta.read_text(encoding="utf-8") == antes
    assert len(leer_relaciones(proyecto, "origen")) == 1


def test_anadir_relacion_persiste_trazabilidad_configurable(proyecto: Path):
    _escribir_doc(proyecto / "00_inbox", "Origen", doc_id="origen")
    _escribir_doc(proyecto / "10_docs", "Destino", doc_id="destino")

    assert añadir_relacion(
        proyecto,
        "origen",
        "destino",
        "apoya",
        "del LLM",
        origen_relacion="ia",
        estado_relacion="propuesto",
    )

    relacion = leer_relaciones(proyecto, "origen")[0]
    assert relacion.origen == "ia"
    assert relacion.estado == "propuesto"
    assert relacion.nota == "del LLM"


def test_anadir_relacion_origen_invalido_no_escribe(proyecto: Path):
    ruta = _escribir_doc(proyecto / "00_inbox", "Origen", doc_id="origen")
    _escribir_doc(proyecto / "10_docs", "Destino", doc_id="destino")
    antes = ruta.read_text(encoding="utf-8")

    with pytest.raises(ValueError, match="manual, ia, importado"):
        añadir_relacion(
            proyecto, "origen", "destino", "apoya", origen_relacion="bot"
        )

    assert ruta.read_text(encoding="utf-8") == antes
    assert leer_relaciones(proyecto, "origen") == []


def test_anadir_relacion_estado_invalido_no_escribe(proyecto: Path):
    ruta = _escribir_doc(proyecto / "00_inbox", "Origen", doc_id="origen")
    _escribir_doc(proyecto / "10_docs", "Destino", doc_id="destino")
    antes = ruta.read_text(encoding="utf-8")

    with pytest.raises(ValueError, match="propuesto, verificado, descartado"):
        añadir_relacion(
            proyecto,
            "origen",
            "destino",
            "apoya",
            estado_relacion="pendiente",
        )

    assert ruta.read_text(encoding="utf-8") == antes
    assert leer_relaciones(proyecto, "origen") == []


def test_leer_relaciones_devuelve_orden_y_lista_vacia(proyecto: Path):
    _escribir_doc(proyecto / "00_inbox", "Origen", doc_id="origen")
    _escribir_doc(proyecto / "10_docs", "Alfa", doc_id="alfa")
    _escribir_doc(proyecto / "10_docs", "Beta", doc_id="beta")

    assert leer_relaciones(proyecto, "origen") == []

    añadir_relacion(proyecto, "origen", "alfa", "apoya")
    añadir_relacion(proyecto, "origen", "beta", "refuta")

    assert [relacion.destino for relacion in leer_relaciones(proyecto, "origen")] == [
        "alfa",
        "beta",
    ]


def test_estadisticas_cuenta_relaciones_por_tipo(proyecto: Path):
    _escribir_doc(proyecto / "00_inbox", "Alfa", doc_id="alfa")
    _escribir_doc(proyecto / "10_docs", "Beta", doc_id="beta")
    _escribir_doc(proyecto / "10_docs", "Gamma", doc_id="gamma")
    añadir_relacion(proyecto, "alfa", "beta", "refuta")
    añadir_relacion(proyecto, "beta", "gamma", "refuta")
    añadir_relacion(proyecto, "beta", "alfa", "apoya")

    datos = estadisticas(proyecto)

    assert datos.relaciones_totales == 3
    assert list(datos.relaciones_por_tipo.items()) == [("refuta", 2), ("apoya", 1)]


def _tres_documentos(proyecto: Path) -> None:
    _escribir_doc(
        proyecto / "00_inbox",
        "Alfa",
        doc_id="alfa",
        autor=["Ludwig von Mises"],
        conceptos=["economía"],
    )
    _escribir_doc(
        proyecto / "10_docs",
        "Beta",
        doc_id="beta",
        autor=["Ludwig Mises"],
        conceptos=["liberalismo"],
    )
    _escribir_doc(
        proyecto / "10_docs",
        "Gamma",
        doc_id="gamma",
        conceptos=["liberalismo"],
        tags=["clásico"],
    )


def test_detectar_candidatos_autores_conceptos_y_sin_senales(proyecto: Path):
    _tres_documentos(proyecto)

    candidatos = detectar_candidatos(proyecto)

    assert [(c.origen, c.destino) for c in candidatos] == [
        ("alfa", "beta"),
        ("beta", "gamma"),
    ]
    assert candidatos[0].señales == {"autor_compartido": ["Ludwig von Mises"]}
    assert candidatos[1].señales == {"conceptos_compartidos": ["liberalismo"]}


def test_detectar_candidatos_tags_compartidos(proyecto: Path):
    _escribir_doc(
        proyecto / "00_inbox", "Alfa", doc_id="alfa", tags=["liberalismo"]
    )
    _escribir_doc(
        proyecto / "10_docs", "Beta", doc_id="beta", tags=["liberalismo"]
    )

    candidatos = detectar_candidatos(proyecto)

    assert len(candidatos) == 1
    assert candidatos[0].señales == {"tags_compartidos": ["liberalismo"]}


def test_detectar_candidatos_ordena_por_origen_y_destino(proyecto: Path):
    for doc_id in ("gamma", "alfa", "beta"):
        _escribir_doc(
            proyecto / "10_docs",
            doc_id.title(),
            doc_id=doc_id,
            autor=["Ana Pérez"],
        )

    candidatos = detectar_candidatos(proyecto)

    assert [(c.origen, c.destino) for c in candidatos] == [
        ("alfa", "beta"),
        ("alfa", "gamma"),
        ("beta", "gamma"),
    ]


def test_detectar_candidatos_cita_directa_del_origen(proyecto: Path):
    _escribir_doc(
        proyecto / "00_inbox",
        "Alfa",
        doc_id="alfa",
        fuente={
            "id": "fuente-beta",
            "tipo": "pdf",
            "archivo_original": "beta.pdf",
            "titulo": "Beta",
        },
    )
    _escribir_doc(proyecto / "10_docs", "Beta", doc_id="beta")

    candidatos = detectar_candidatos(proyecto)

    assert candidatos[0].señales == {"cita_directa": "alfa cita a beta"}


def test_detectar_candidatos_cita_directa_del_destino(proyecto: Path):
    _escribir_doc(proyecto / "00_inbox", "Alfa", doc_id="alfa")
    _escribir_doc(
        proyecto / "10_docs",
        "Beta",
        doc_id="beta",
        fuente={
            "id": "fuente-alfa",
            "tipo": "pdf",
            "archivo_original": "alfa.pdf",
            "titulo": "Alfa",
        },
    )

    candidatos = detectar_candidatos(proyecto)

    assert candidatos[0].señales == {"cita_directa": "beta cita a alfa"}


def test_detectar_candidatos_proyecto_vacio(proyecto: Path):
    assert detectar_candidatos(proyecto) == []


def test_detectar_candidatos_falla_sin_proyecto(tmp_path: Path):
    with pytest.raises(FileNotFoundError, match="oc init"):
        detectar_candidatos(tmp_path)


def test_detectar_candidatos_no_modifica_archivos(proyecto: Path):
    _tres_documentos(proyecto)
    antes = {
        ruta: ruta.read_bytes()
        for ruta in sorted(proyecto.rglob("*"))
        if ruta.is_file()
    }

    detectar_candidatos(proyecto)

    despues = {
        ruta: ruta.read_bytes()
        for ruta in sorted(proyecto.rglob("*"))
        if ruta.is_file()
    }
    assert despues == antes


def test_par_candidato_es_inmutable(proyecto: Path):
    _tres_documentos(proyecto)
    candidato = detectar_candidatos(proyecto)[0]

    with pytest.raises(FrozenInstanceError):
        candidato.origen = "otro"


# --- referencias_entrantes / eliminar_documento ------------------------------

_HASH_DEPENDENCIA = "sha256:" + "b" * 64


def _escribir_con_dependencia(
    directorio: Path, titulo: str, doc_id: str, destino: str
) -> Path:
    doc = ensamblar_documento(
        "Cuerpo del documento.",
        {"titulo": titulo, "tags": [], "conceptos": [], "resumen": "Resumen."},
        {"id": "fuente-origen", "tipo": "pdf", "archivo_original": "origen.pdf"},
    )
    doc.id = doc_id
    doc.basado_en = [
        DependenciaDocumento(documento_id=destino, hash_cuerpo=_HASH_DEPENDENCIA)
    ]
    directorio.mkdir(parents=True, exist_ok=True)
    ruta = directorio / f"{doc_id}.md"
    ruta.write_text(doc.to_markdown("Cuerpo del documento."), encoding="utf-8")
    return ruta


def test_referencias_entrantes_detecta_relacion_y_dependencia(proyecto: Path):
    _escribir_doc(proyecto / "00_inbox", "Alfa", doc_id="alfa")
    _escribir_doc(proyecto / "00_inbox", "Delta", doc_id="delta")
    _escribir_con_dependencia(proyecto / "00_inbox", "Beta", "beta", "alfa")
    _escribir_con_dependencia(proyecto / "10_docs", "Gamma", "gamma", "alfa")
    añadir_relacion(proyecto, "beta", "delta", "cita")
    añadir_relacion(proyecto, "beta", "alfa", "apoya")

    referencias = referencias_entrantes(proyecto, "alfa")

    assert referencias == [
        ReferenciaEntrante("beta", "basado_en", 0),
        ReferenciaEntrante("beta", "relacion", 1),
        ReferenciaEntrante("gamma", "basado_en", 0),
    ]


def test_eliminar_sin_referencias_borra_solo_el_fichero(proyecto: Path):
    ruta = _escribir_doc(proyecto / "00_inbox", "Alfa", doc_id="alfa")
    otra = _escribir_doc(proyecto / "10_docs", "Beta", doc_id="beta")
    antes = otra.read_bytes()

    resumen = eliminar_documento(proyecto, "alfa")

    assert resumen == ResumenBorrado("alfa", 0, 0)
    assert not ruta.exists()
    assert otra.read_bytes() == antes


def test_eliminar_cascade_purga_y_preserva_cuerpos(proyecto: Path):
    alfa = _escribir_doc(proyecto / "00_inbox", "Alfa", doc_id="alfa")
    _escribir_doc(proyecto / "00_inbox", "Beta", doc_id="beta")
    _escribir_con_dependencia(proyecto / "10_docs", "Gamma", "gamma", "alfa")
    añadir_relacion(proyecto, "beta", "alfa", "apoya")
    _, cuerpo_beta = leer_documento(proyecto, "beta")
    _, cuerpo_gamma = leer_documento(proyecto, "gamma")

    resumen = eliminar_documento(proyecto, "alfa", cascade=True)

    assert resumen == ResumenBorrado("alfa", 2, 2)
    assert not alfa.exists()
    assert leer_relaciones(proyecto, "beta") == []
    assert leer_metadatos(proyecto, "gamma").basado_en == []
    assert leer_documento(proyecto, "beta")[1] == cuerpo_beta
    assert leer_documento(proyecto, "gamma")[1] == cuerpo_gamma


def test_eliminar_sin_cascade_con_referencias_no_borra(proyecto: Path):
    alfa = _escribir_doc(proyecto / "00_inbox", "Alfa", doc_id="alfa")
    beta = _escribir_doc(proyecto / "00_inbox", "Beta", doc_id="beta")
    añadir_relacion(proyecto, "beta", "alfa", "apoya")
    antes_beta = beta.read_bytes()

    with pytest.raises(
        ValueError, match=r"1 referencias entrantes en 1 documentos.*--cascade"
    ):
        eliminar_documento(proyecto, "alfa")

    assert alfa.exists()
    assert beta.read_bytes() == antes_beta


def test_eliminar_capitulos_intactos(proyecto: Path):
    alfa = _escribir_doc(proyecto / "00_inbox", "Alfa", doc_id="alfa")
    capitulo = ensamblar_documento(
        "Cuerpo del capítulo.",
        {"titulo": "Alfa — Capítulo 1", "tags": [], "conceptos": [], "resumen": "R."},
        {"id": "fuente-origen", "tipo": "pdf", "archivo_original": "origen.pdf"},
    )
    capitulo.id = "alfa-cap-01"
    capitulo.libro_original = "alfa"
    capitulo.numero_capitulo = 1
    ruta_capitulo = proyecto / "10_docs" / "alfa-cap-01.md"
    ruta_capitulo.write_text(
        capitulo.to_markdown("Cuerpo del capítulo."), encoding="utf-8"
    )
    añadir_relacion(proyecto, "alfa-cap-01", "alfa", "apoya")
    antes_capitulo = ruta_capitulo.read_bytes()

    resumen = eliminar_documento(proyecto, "alfa", cascade=True)

    assert resumen == ResumenBorrado("alfa", 0, 0)
    assert not alfa.exists()
    assert ruta_capitulo.read_bytes() == antes_capitulo
    assert leer_metadatos(proyecto, "alfa-cap-01").libro_original == "alfa"


def test_eliminar_documento_desconocido(proyecto: Path):
    with pytest.raises(FileNotFoundError, match="No existe el documento"):
        eliminar_documento(proyecto, "fantasma")


def test_referencias_y_eliminar_fallan_sin_proyecto(tmp_path: Path):
    with pytest.raises(FileNotFoundError, match="oc init"):
        referencias_entrantes(tmp_path, "alfa")
    with pytest.raises(FileNotFoundError, match="oc init"):
        eliminar_documento(tmp_path, "alfa")


def test_estadisticas_cuenta_criterios_por_nivel(proyecto: Path):
    from core.generation.criterion import crear_criterio

    crear_criterio(proyecto, "Obligación uno", "obligacion")
    crear_criterio(proyecto, "Obligación dos", "obligacion")
    crear_criterio(proyecto, "Preferencia uno", "preferencia")

    stats = estadisticas(proyecto)

    assert stats.criterios_totales == 3
    assert stats.criterios_por_nivel == {"obligacion": 2, "preferencia": 1}
    assert stats.por_tipo == {"criterio": 3}


def test_estadisticas_sin_criterios_da_cero(proyecto: Path):
    stats = estadisticas(proyecto)

    assert stats.criterios_totales == 0
    assert stats.criterios_por_nivel == {}


# ---------------------------------------------------------------------------
# vigencia tracing (spec: add-vigencia-tracing)
# ---------------------------------------------------------------------------

AHORA = datetime(2026, 12, 10, 12, 0, tzinfo=timezone.utc)


def _hace(dias: int) -> datetime:
    return AHORA - timedelta(days=dias)


def _escribir_vigente(
    directorio: Path,
    titulo: str,
    doc_id: str,
    *,
    fecha_verificacion: datetime | None = None,
    nivel_confianza: str | None = None,
    verificado_por: str | None = None,
    fuente_verificacion: str | None = None,
    caduca_en: datetime | None = None,
    estado: str = "vigente",
) -> Path:
    ruta = _escribir_doc(directorio, titulo, doc_id=doc_id)
    texto = ruta.read_text(encoding="utf-8")
    doc = DocumentoMetadata.desde_markdown(texto)
    _, cuerpo = texto.split("---", 2)[1:]
    doc.vigencia = VigenciaMetadata(
        estado=estado,
        fecha_verificacion=fecha_verificacion,
        nivel_confianza=nivel_confianza,
        verificado_por=verificado_por,
        fuente_verificacion=fuente_verificacion,
        caduca_en=caduca_en,
    )
    ruta.write_text(doc.to_frontmatter() + cuerpo, encoding="utf-8")
    return ruta


def test_documentos_vencidos_filtra_por_umbral(proyecto: Path):
    _escribir_vigente(
        proyecto / "00_inbox",
        "Reciente",
        "reciente",
        fecha_verificacion=_hace(10),
        nivel_confianza="alto",
    )
    _escribir_vigente(
        proyecto / "10_docs",
        "Viejo",
        "viejo",
        fecha_verificacion=_hace(200),
        nivel_confianza="medio",
        verificado_por="luis",
    )
    _escribir_vigente(proyecto / "10_docs", "Sin fecha", "sin-fecha")

    vencidos = documentos_vencidos(proyecto, ahora=AHORA)

    assert [vencido.id for vencido in vencidos] == ["viejo"]
    assert vencidos[0].dias_desde_verificacion == 200
    assert vencidos[0].nivel_confianza == "medio"
    assert vencidos[0].verificado_por == "luis"
    assert vencidos[0].ruta_relativa == "10_docs/viejo.md"


def test_documentos_vencidos_umbral_estricto(proyecto: Path):
    _escribir_vigente(
        proyecto / "00_inbox", "Justo", "justo", fecha_verificacion=_hace(180)
    )
    _escribir_vigente(
        proyecto / "00_inbox", "Pasado", "pasado", fecha_verificacion=_hace(181)
    )

    vencidos = documentos_vencidos(proyecto, ahora=AHORA)

    assert [vencido.id for vencido in vencidos] == ["pasado"]


def test_documentos_vencidos_umbral_personalizado(proyecto: Path):
    _escribir_vigente(
        proyecto / "00_inbox", "Viejo", "viejo", fecha_verificacion=_hace(200)
    )

    assert documentos_vencidos(proyecto, dias_max=365, ahora=AHORA) == []


def test_documentos_vencidos_ordena_dias_desc_luego_id(proyecto: Path):
    _escribir_vigente(
        proyecto / "00_inbox", "Beta", "beta", fecha_verificacion=_hace(200)
    )
    _escribir_vigente(
        proyecto / "00_inbox", "Alfa", "alfa", fecha_verificacion=_hace(200)
    )
    _escribir_vigente(
        proyecto / "10_docs", "Gamma", "gamma", fecha_verificacion=_hace(250)
    )

    vencidos = documentos_vencidos(proyecto, ahora=AHORA)

    assert [vencido.id for vencido in vencidos] == ["gamma", "alfa", "beta"]


def test_documentos_vencidos_trata_fecha_naive_como_utc(proyecto: Path):
    _escribir_vigente(
        proyecto / "00_inbox",
        "Naive",
        "naive",
        fecha_verificacion=datetime(2026, 6, 1),
    )

    vencidos = documentos_vencidos(proyecto, ahora=AHORA)

    assert vencidos[0].dias_desde_verificacion == 192


def test_vigencia_caducada_filtra_por_caduca_en(proyecto: Path):
    _escribir_vigente(
        proyecto / "00_inbox",
        "Pasado",
        "pasado",
        fecha_verificacion=_hace(10),
        caduca_en=AHORA - timedelta(days=1),
    )
    _escribir_vigente(
        proyecto / "00_inbox",
        "Futuro",
        "futuro",
        fecha_verificacion=_hace(10),
        caduca_en=AHORA + timedelta(days=1),
    )
    _escribir_vigente(
        proyecto / "00_inbox", "Sin caducidad", "sin-caducidad",
        fecha_verificacion=_hace(10),
    )

    caducados = vigencia_caducada(proyecto, ahora=AHORA)

    assert [caducado.id for caducado in caducados] == ["pasado"]


def test_vigencia_caducada_ordena_dias_desc_con_none_al_final(proyecto: Path):
    _escribir_vigente(
        proyecto / "00_inbox",
        "Antiguo",
        "antiguo",
        fecha_verificacion=_hace(300),
        caduca_en=AHORA - timedelta(days=1),
    )
    _escribir_vigente(
        proyecto / "00_inbox",
        "Reciente",
        "reciente",
        fecha_verificacion=_hace(100),
        caduca_en=AHORA - timedelta(days=1),
    )
    _escribir_vigente(
        proyecto / "00_inbox",
        "Sin fecha",
        "sin-fecha",
        estado="obsoleto",
        caduca_en=AHORA - timedelta(days=1),
    )

    caducados = vigencia_caducada(proyecto, ahora=AHORA)

    assert [caducado.id for caducado in caducados] == [
        "antiguo",
        "reciente",
        "sin-fecha",
    ]
    assert caducados[-1].dias_desde_verificacion is None


def test_documentos_vencidos_y_caducados_fallan_sin_proyecto(tmp_path: Path):
    with pytest.raises(FileNotFoundError, match="oc init"):
        documentos_vencidos(tmp_path)
    with pytest.raises(FileNotFoundError, match="oc init"):
        vigencia_caducada(tmp_path)


def test_documentos_vencidos_y_caducados_no_modifican_archivos(proyecto: Path):
    ruta = _escribir_vigente(
        proyecto / "00_inbox",
        "Viejo",
        "viejo",
        fecha_verificacion=_hace(200),
        caduca_en=AHORA - timedelta(days=1),
    )
    antes = ruta.read_bytes()

    documentos_vencidos(proyecto, ahora=AHORA)
    vigencia_caducada(proyecto, ahora=AHORA)

    assert ruta.read_bytes() == antes


def test_actualizar_vigencia_escribe_trazabilidad_y_preserva_cuerpo(proyecto: Path):
    ruta = _escribir_vigente(proyecto / "00_inbox", "Alfa", "alfa")
    _, cuerpo_antes = leer_documento(proyecto, "alfa")

    doc = actualizar_vigencia(
        proyecto,
        "alfa",
        confianza="alto",
        fuente="https://ejemplo.org",
        verificado_por="luis",
        ahora=AHORA,
    )

    assert doc.vigencia.fecha_verificacion == AHORA
    assert doc.vigencia.estado == "vigente"
    assert doc.vigencia.nivel_confianza == "alto"
    assert doc.vigencia.verificado_por == "luis"
    assert doc.vigencia.fuente_verificacion == "https://ejemplo.org"
    _, cuerpo_despues = leer_documento(proyecto, "alfa")
    assert cuerpo_despues == cuerpo_antes


def test_actualizar_vigencia_conserva_campos_no_dados(proyecto: Path):
    caduca = AHORA + timedelta(days=30)
    _escribir_vigente(
        proyecto / "00_inbox",
        "Alfa",
        "alfa",
        fecha_verificacion=_hace(5),
        fuente_verificacion="libro original",
        caduca_en=caduca,
    )

    doc = actualizar_vigencia(
        proyecto, "alfa", confianza="bajo", verificado_por="ana", ahora=AHORA
    )

    assert doc.vigencia.fuente_verificacion == "libro original"
    assert doc.vigencia.caduca_en == caduca


def test_actualizar_vigencia_confianza_invalida_no_escribe(proyecto: Path):
    ruta = _escribir_vigente(proyecto / "00_inbox", "Alfa", "alfa")
    antes = ruta.read_text(encoding="utf-8")

    with pytest.raises(ValueError) as exc:
        actualizar_vigencia(proyecto, "alfa", confianza="altisimo", ahora=AHORA)

    message = str(exc.value)
    for allowed in ("alto", "medio", "bajo"):
        assert allowed in message
    assert ruta.read_text(encoding="utf-8") == antes


def test_actualizar_vigencia_desconocido_o_sin_proyecto_falla(tmp_path: Path):
    (tmp_path / "00_inbox").mkdir()
    (tmp_path / "10_docs").mkdir()

    with pytest.raises(FileNotFoundError, match="No existe el documento"):
        actualizar_vigencia(tmp_path, "fantasma")

    with pytest.raises(FileNotFoundError, match="oc init"):
        actualizar_vigencia(tmp_path / "sin-proyecto", "alfa")


# ---------------------------------------------------------------------------
# vigencia por ruta de archivo (spec: fix-verify-vigencia-paths)
# ---------------------------------------------------------------------------


def test_actualizar_vigencia_ruta_absoluta_valida(proyecto: Path):
    ruta = _escribir_vigente(proyecto / "10_docs", "Alfa", "alfa")
    otra = _escribir_vigente(proyecto / "00_inbox", "Beta", "beta")
    _, cuerpo_antes = leer_documento(proyecto, "alfa")
    bytes_antes = ruta.read_bytes()
    otros_bytes = otra.read_bytes()
    arg = str(ruta.resolve())

    doc = actualizar_vigencia(proyecto, arg, confianza="alto", ahora=AHORA)

    assert doc.id == "alfa"
    assert doc.vigencia.fecha_verificacion == AHORA
    assert doc.vigencia.nivel_confianza == "alto"
    _, cuerpo_despues = leer_documento(proyecto, "alfa")
    assert cuerpo_despues == cuerpo_antes
    assert ruta.read_bytes() != bytes_antes
    assert otra.read_bytes() == otros_bytes


def test_actualizar_vigencia_ruta_relativa_valida(
    proyecto: Path, monkeypatch: pytest.MonkeyPatch
):
    ruta = _escribir_vigente(proyecto / "00_inbox", "Alfa", "alfa")
    _, cuerpo_antes = leer_documento(proyecto, "alfa")
    monkeypatch.chdir(proyecto)

    doc = actualizar_vigencia(proyecto, "00_inbox/alfa.md", ahora=AHORA)

    assert doc.id == "alfa"
    assert doc.vigencia.fecha_verificacion == AHORA
    assert leer_documento(proyecto, "alfa")[1] == cuerpo_antes


def test_actualizar_vigencia_ruta_a_draft_con_entidad_falla_con_hint(proyecto: Path):
    draft = proyecto / "_meta" / "queue_drafts" / "jesus-huerta-de-soto.md"
    draft.parent.mkdir(parents=True, exist_ok=True)
    draft.write_text(
        '---\nentidad: "Jesús Huerta de Soto"\ntipo: autor\n---\nCuerpo.\n',
        encoding="utf-8",
    )
    antes = draft.read_bytes()
    arg = str(draft.resolve())

    with pytest.raises(FileNotFoundError) as exc:
        actualizar_vigencia(proyecto, arg, ahora=AHORA)

    assert str(exc.value) == (
        f"'{arg}' existe pero no es un documento de vigencia. "
        'Para verificarlo usa: oc verify --entity "Jesús Huerta de Soto"'
    )
    assert draft.read_bytes() == antes


def test_actualizar_vigencia_ruta_sin_entidad_cae_al_stem(proyecto: Path):
    perfil = proyecto / "_meta" / "perfiles" / "friedrich-hayek.md"
    perfil.parent.mkdir(parents=True, exist_ok=True)
    perfil.write_text("---\ntipo: concepto\n---\nCuerpo.\n", encoding="utf-8")
    antes = perfil.read_bytes()
    arg = str(perfil.resolve())

    with pytest.raises(FileNotFoundError) as exc:
        actualizar_vigencia(proyecto, arg, ahora=AHORA)

    assert str(exc.value) == (
        f"'{arg}' existe pero no es un documento de vigencia. "
        'Para verificarlo usa: oc verify --entity "friedrich-hayek"'
    )
    assert perfil.read_bytes() == antes


def test_actualizar_vigencia_ruta_en_directorio_gestionado_invalido(proyecto: Path):
    roto = proyecto / "10_docs" / "roto.md"
    roto.write_text("sin frontmatter\n", encoding="utf-8")
    antes = roto.read_bytes()
    arg = str(roto.resolve())

    with pytest.raises(FileNotFoundError) as exc:
        actualizar_vigencia(proyecto, arg, ahora=AHORA)

    assert str(exc.value) == (
        f"'{arg}' existe pero su frontmatter no es un documento válido."
    )
    assert roto.read_bytes() == antes


def test_actualizar_vigencia_ruta_inexistente_mantiene_mensaje(proyecto: Path):
    with pytest.raises(FileNotFoundError) as exc:
        actualizar_vigencia(proyecto, "no/existe.md", ahora=AHORA)

    assert str(exc.value) == "No existe el documento 'no/existe.md'."


def test_actualizar_vigencia_directorio_no_es_candidato(proyecto: Path):
    arg = str((proyecto / "10_docs").resolve())

    with pytest.raises(FileNotFoundError) as exc:
        actualizar_vigencia(proyecto, arg, ahora=AHORA)

    assert str(exc.value) == f"No existe el documento '{arg}'."


def test_actualizar_vigencia_symlink_a_documento_valido(proyecto: Path):
    objetivo = _escribir_vigente(proyecto / "10_docs", "Alfa", "alfa")
    enlace = proyecto / "10_docs" / "enlace-alfa.md"
    enlace.symlink_to(objetivo)
    _, cuerpo_antes = leer_documento(proyecto, "alfa")

    doc = actualizar_vigencia(proyecto, str(enlace), ahora=AHORA)

    assert doc.id == "alfa"
    assert doc.vigencia.fecha_verificacion == AHORA
    assert leer_documento(proyecto, "alfa")[1] == cuerpo_antes


def test_actualizar_vigencia_symlink_roto_falla_como_no_existente(proyecto: Path):
    enlace = proyecto / "10_docs" / "roto-link.md"
    enlace.symlink_to(proyecto / "10_docs" / "ausente.md")
    arg = str(enlace)

    with pytest.raises(FileNotFoundError) as exc:
        actualizar_vigencia(proyecto, arg, ahora=AHORA)

    assert str(exc.value) == f"No existe el documento '{arg}'."


def test_actualizar_vigencia_id_no_path_like_no_tiene_shadowing(proyecto: Path):
    _escribir_vigente(proyecto / "10_docs", "Alfa", "alfa")
    shadow = proyecto / "alfa"
    shadow.write_text("archivo sin extension\n", encoding="utf-8")
    antes = shadow.read_bytes()

    doc = actualizar_vigencia(proyecto, "alfa", ahora=AHORA)

    assert doc.id == "alfa"
    assert doc.vigencia.fecha_verificacion == AHORA
    assert shadow.read_bytes() == antes


def test_estadisticas_cuenta_vencidos_y_confianza(proyecto: Path):
    _escribir_vigente(
        proyecto / "00_inbox",
        "Alto",
        "alto",
        fecha_verificacion=_hace(200),
        nivel_confianza="alto",
    )
    _escribir_vigente(
        proyecto / "00_inbox",
        "Medio",
        "medio",
        fecha_verificacion=_hace(190),
        nivel_confianza="medio",
    )
    _escribir_vigente(
        proyecto / "00_inbox",
        "Sin verificar",
        "sin-verificar",
        fecha_verificacion=_hace(400),
    )
    _escribir_vigente(
        proyecto / "00_inbox",
        "Reciente",
        "reciente",
        fecha_verificacion=_hace(10),
        nivel_confianza="alto",
    )

    stats = estadisticas(proyecto)

    assert stats.vencidos == 3
    assert stats.vencidos_por_confianza == {
        "alto": 1,
        "medio": 1,
        "sin_verificar": 1,
    }


def test_estadisticas_sin_vencidos_da_cero(proyecto: Path):
    _escribir_vigente(
        proyecto / "00_inbox",
        "Reciente",
        "reciente",
        fecha_verificacion=datetime.now(timezone.utc),
        nivel_confianza="alto",
    )

    stats = estadisticas(proyecto)

    assert stats.vencidos == 0
    assert stats.vencidos_por_confianza == {}

