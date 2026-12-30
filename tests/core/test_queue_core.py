"""Tests de core.queue.

Spec: openspec/changes/add-queue-command/specs/core-queue/spec.md
Spec: openspec/changes/add-queue-remove-clear/specs/core-queue/spec.md
Spec: openspec/changes/fix-queue-candidatos/specs/core-queue/spec.md
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest

from core.queue import (
    ARCHIVO_COLA,
    AVISO_FJHSB,
    AVISO_GENERICO,
    CABECERA_COLA,
    CARPETA_BORRADORES,
    CARPETA_ERRORES,
    ErrorInfraestructuraLLM,
    META_PERFILES,
    añadir_item,
    clave_entidad,
    eliminar_item,
    leer_items,
    limpiar_cola,
    perfil_existe,
    procesar_cola,
    renderizar_aviso,
    serializar_item,
    _parsear_linea,
)


class FakeLLM:
    """Devuelve respuestas en orden y registra los prompts."""

    def __init__(self, *respuestas: str):
        self.respuestas = list(respuestas)
        self.prompts: list[str] = []

    def generar(self, prompt: str) -> str:
        self.prompts.append(prompt)
        if not self.respuestas:
            raise AssertionError("El test no previó suficientes respuestas del LLM")
        return self.respuestas.pop(0)


class FallaInfraLLM:
    def generar(self, prompt: str) -> str:
        raise ValueError("No se pudo contactar con Ollama")


def _escribir_cola(tmp_path: Path, texto: str) -> Path:
    ruta = tmp_path / ARCHIVO_COLA
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(texto, encoding="utf-8")
    return ruta


def _cuerpo_de_borrador(texto: str) -> str:
    return texto.split("---\n", 2)[2].lstrip("\n")


def _frontmatter_de_borrador(texto: str) -> dict:
    import yaml

    return yaml.safe_load(texto.split("---\n", 2)[1])


def _resolucion(entidad: str, candidatos: list[str] | None = None, confianza: str = "alta") -> str:
    import json

    return json.dumps(
        {
            "entidad_resuelta": entidad,
            "candidatos": candidatos if candidatos is not None else [entidad],
            "confianza": confianza,
        },
        ensure_ascii=False,
    )


def _borrador(resumen: str = "Resumen preliminar.") -> str:
    import json

    return json.dumps(
        {
            "resumen": resumen,
            "ideas_clave": ["Idea uno", "Idea dos"],
            "obras": [{"titulo": "Obra de prueba"}],
            "variantes": ["Variante"],
        },
        ensure_ascii=False,
    )


# --- Gramática y estados ---


@pytest.mark.parametrize(
    "linea,estado,marca",
    [
        ("- [ ] [autor] Ada Lovelace", "pendiente", " "),
        ("- [ ] [obra] El capital — autor: Karl Marx", "pendiente", " "),
        (
            "- [ ] [obra] El capital — contexto: Economía · autor: Karl Marx",
            "pendiente",
            " ",
        ),
        (
            "- [x] [autor] Ada Lovelace — procesado: 2026-12-29 · borrador: _meta/queue_drafts/ada.md",
            "procesado",
            "x",
        ),
        (
            "- [ ] [autor] Murray — estado: necesita_clarificación · candidatos: Charles Murray, Murray Rothbard",
            "necesita_clarificación",
            " ",
        ),
        ("- [x] [obra] El capital — estado: ya_existe · procesado: 2026-12-29", "ya_existe", "x"),
        ("- [ ] [concepto] Foo — estado: error · detalle: JSON inválido", "error", " "),
    ],
)
def test_gramatica_acepta_estados_canonicos(linea: str, estado: str, marca: str) -> None:
    item = _parsear_linea(linea, 1)
    assert item is not None
    assert item.estado == estado
    assert item.marca == marca
    assert serializar_item(item) == linea


def test_gramatica_ignora_comentarios_y_blancos() -> None:
    assert _parsear_linea("# Comentario", 1) is None
    assert _parsear_linea("   ", 2) is None


@pytest.mark.parametrize(
    "linea",
    [
        "- [X] [autor] Ada",
        "- [ ] [otro] Ada",
        "- [ ] [autor] ",
        "- [ ] [autor] Ada — contexto: ",
        "- [ ] [autor] Ada — procesado: 2026-12-99 · borrador: x.md",
        "- [ ] [autor] Ada — estado: ya_existe",
        "- [x] [autor] Ada — estado: ya_existe",
        "- [x] [autor] Ada",
        "- [ ] [autor] Ada — estado: necesita_clarificación",
        "- [ ] [autor] Ada — estado: error",
        "- [ ] [autor] Ada — estado: error · detalle: x · borrador: y.md",
        "- [ ] [concepto] Ada — autor: Karl Marx",
        "- [ ] [autor] Ada — desconocida: valor",
        "- [ ] [autor] Ada — contexto: a · contexto: b",
        "texto que no es checklist",
    ],
)
def test_gramatica_rechaza_lineas_invalidas(linea: str) -> None:
    with pytest.raises(ValueError):
        _parsear_linea(linea, 7)


def test_leer_items_respeta_orden_y_error_en_archivo_malformado(tmp_path: Path) -> None:
    _escribir_cola(
        tmp_path,
        "# Cola\n\n- [ ] [autor] Ada\n- [ ] [concepto] Entropía\n",
    )
    items = leer_items(tmp_path)
    assert [i.entidad for i in items] == ["Ada", "Entropía"]
    _escribir_cola(tmp_path, "- [ ] [autor] Ada\nesto no vale\n")
    with pytest.raises(ValueError, match="Línea 2"):
        leer_items(tmp_path)


# --- añadir_item y dedupe ---


def test_añadir_item_crea_archivo_y_dedupe_normalizado(tmp_path: Path) -> None:
    r1 = añadir_item(tmp_path, tipo="autor", entidad="  Ada Lovelace ", contexto="matemática")
    assert r1.creado is True
    assert r1.duplicado is False
    assert r1.linea == "- [ ] [autor] Ada Lovelace — contexto: matemática"
    assert (tmp_path / ARCHIVO_COLA).read_text(encoding="utf-8") == (
        CABECERA_COLA + r1.linea + "\n"
    )

    r2 = añadir_item(tmp_path, tipo="autor", entidad="Ada  Lovelace")
    assert r2.duplicado is True
    assert leer_items(tmp_path).__len__() == 1


def test_añadir_item_reencola_estado_terminal(tmp_path: Path) -> None:
    hoy = date.today().isoformat()
    _escribir_cola(
        tmp_path,
        f"- [x] [autor] Ada Lovelace — procesado: {hoy} · borrador: _meta/queue_drafts/ada.md\n"
        "- [ ] [concepto] Otra cosa\n",
    )
    res = añadir_item(tmp_path, tipo="autor", entidad="Ada Lovelace")
    assert res.duplicado is False
    assert len(leer_items(tmp_path)) == 3


def test_añadir_item_valida_tipo_y_autor(tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        añadir_item(tmp_path, tipo="otro", entidad="X")
    with pytest.raises(ValueError):
        añadir_item(tmp_path, tipo="autor", entidad="Ada", autor="Nadie")
    with pytest.raises(ValueError):
        añadir_item(tmp_path, tipo="autor", entidad="Ada — contexto: x")


def test_clave_entidad_delega_normalizacion() -> None:
    assert clave_entidad("autor", "  ADA Lovelace ") == clave_entidad("autor", "Ada Lovelace")
    assert clave_entidad("obra", "El Capital") == clave_entidad("obra", "el capital")


# --- Detección de existentes (sin LLM) ---


def _crear_perfil(tmp_path: Path, nombre_archivo: str, entidad: str, variantes: list[str] | None = None) -> None:
    import yaml

    datos: dict = {"entidad": entidad, "titulo": entidad, "estado": "pendiente_revision"}
    if variantes:
        datos["variantes"] = variantes
    ruta = tmp_path / "_meta" / "perfiles" / nombre_archivo
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(
        "---\n" + yaml.safe_dump(datos, sort_keys=False, allow_unicode=True) + "---\n\nCuerpo\n",
        encoding="utf-8",
    )


def test_perfil_existe_por_slug_y_variantes(tmp_path: Path) -> None:
    _crear_perfil(tmp_path, "ada-lovelace.md", "Ada Lovelace", ["Augusta Ada Byron"])
    assert perfil_existe(tmp_path, "autor", "Ada Lovelace") is True
    assert perfil_existe(tmp_path, "autor", "Ada  Lovelace") is True
    assert perfil_existe(tmp_path, "autor", "Augusta Ada Byron") is True
    assert perfil_existe(tmp_path, "autor", "Alan Turing") is False
    assert perfil_existe(tmp_path, "obra", "Ada Lovelace") is True  # slug coincide


def test_perfil_existe_sin_directorio(tmp_path: Path) -> None:
    assert perfil_existe(tmp_path, "autor", "Ada") is False


# --- Procesamiento ---


def test_procesar_cola_genera_borrador_valido_y_marca_procesado(tmp_path: Path) -> None:
    hoy = date.today().isoformat()
    _escribir_cola(
        tmp_path,
        "# Cola\n\n- [ ] [autor] Ada Lovelace\n- [ ] [obra] El capital — autor: Karl Marx\n",
    )
    llm = FakeLLM(
        _resolucion("Ada Lovelace"),
        _borrador("Pionera de la computación."),
        _resolucion("El capital"),
        _borrador("Crítica de la economía política."),
    )
    resultado = procesar_cola(tmp_path, llm=llm)
    assert resultado.procesados == 2
    assert resultado.hubo_errores is False
    assert len(llm.prompts) == 4

    cola = (tmp_path / ARCHIVO_COLA).read_text(encoding="utf-8")
    assert cola.startswith("# Cola\n\n")
    assert (
        f"- [x] [autor] Ada Lovelace — procesado: {hoy} · "
        "borrador: _meta/queue_drafts/ada-lovelace.md"
    ) in cola
    borrador = (tmp_path / CARPETA_BORRADORES / "ada-lovelace.md").read_text(encoding="utf-8")
    assert borrador.startswith("---\n")
    post = _frontmatter_de_borrador(borrador)
    assert post["candidatos_propuestos"] == []  # resolución no ambigua (N=1)
    cuerpo = _cuerpo_de_borrador(borrador)
    assert cuerpo.startswith("<!--\n")
    assert "## Resumen\n\nPionera de la computación." in cuerpo
    assert "## Referencias\n\n_(pendiente de oc enrich-profiles)_" in cuerpo


def test_procesar_cola_existente_sin_llm(tmp_path: Path) -> None:
    _crear_perfil(tmp_path, "ada-lovelace.md", "Ada Lovelace")
    hoy = date.today().isoformat()
    _escribir_cola(tmp_path, "- [ ] [autor] Ada Lovelace\n")
    llm = FakeLLM()
    resultado = procesar_cola(tmp_path, llm=llm)
    assert resultado.ya_existe == 1
    assert llm.prompts == []
    assert (tmp_path / ARCHIVO_COLA).read_text(encoding="utf-8") == (
        f"- [x] [autor] Ada Lovelace — estado: ya_existe · procesado: {hoy}\n"
    )
    assert not (tmp_path / CARPETA_BORRADORES).exists()


def test_procesar_cola_ambiguedad_sin_input_marca_clarificacion(tmp_path: Path) -> None:
    _escribir_cola(tmp_path, "- [ ] [autor] Murray\n")
    llm = FakeLLM(_resolucion("", ["Charles Murray", "Murray Rothbard"], "baja"))
    resultado = procesar_cola(tmp_path, llm=llm, no_input=True)
    assert resultado.clarificaciones == 1
    assert len(llm.prompts) == 1
    # Sin borrador: la trazabilidad de los N candidatos vive en la línea de cola.
    assert not (tmp_path / CARPETA_BORRADORES).exists()
    assert (tmp_path / ARCHIVO_COLA).read_text(encoding="utf-8") == (
        "- [ ] [autor] Murray — estado: necesita_clarificación · "
        "candidatos: Charles Murray, Murray Rothbard\n"
    )


def test_procesar_cola_ambiguedad_interactiva_usa_eleccion(tmp_path: Path) -> None:
    hoy = date.today().isoformat()
    _escribir_cola(tmp_path, "- [ ] [autor] Murray\n")
    llm = FakeLLM(
        _resolucion("", ["Charles Murray", "Murray Rothbard"], "baja"),
        _borrador(),
    )
    resultado = procesar_cola(
        tmp_path,
        llm=llm,
        interactivo=True,
        elegir_candidato=lambda _e, candidatos: candidatos[1],
    )
    assert resultado.procesados == 1
    assert (tmp_path / CARPETA_BORRADORES / "murray-rothbard.md").is_file()
    assert (tmp_path / ARCHIVO_COLA).read_text(encoding="utf-8") == (
        f"- [x] [autor] Murray — procesado: {hoy} · "
        "borrador: _meta/queue_drafts/murray-rothbard.md\n"
    )


def test_procesar_cola_ambiguedad_interactiva_registra_todos_los_candidatos(
    tmp_path: Path,
) -> None:
    # Diagnóstico (task 2.1): reproducir el artefacto reportado donde
    # _meta/queue_drafts/murray-rothbard.md guardaba solo ["Charles Murray"]
    # pese a que el LLM propuso 2 candidatos y el usuario eligió la opción 2.
    # Inspección forense (HEAD): (a) los artefactos reales presentes en este repo
    # y en /tmp/queue-test conservan AMBOS candidatos; (b) no hay filtro
    # `[c for c in candidatos if c != elegido]` en la rama interactiva de
    # core/queue.py (grep vacío); la línea 838 serializa
    # `list(resolucion.candidatos)` desde el commit original 8b5ae1d.
    # Si este test PASA en HEAD, la serialización/camino interactivo cumple y el
    # artefacto observado provino de otra versión o de una respuesta LLM cuyo
    # parse canónico dejó N=1; la desviación real a corregir es N<=1 -> [].
    _escribir_cola(tmp_path, "- [ ] [autor] Murray\n")
    llm = FakeLLM(
        _resolucion("", ["Charles Murray", "Murray Rothbard"], "baja"),
        _borrador(),
    )
    resultado = procesar_cola(
        tmp_path,
        llm=llm,
        interactivo=True,
        elegir_candidato=lambda _e, candidatos: candidatos[1],  # elige Murray Rothbard
    )
    assert resultado.procesados == 1
    borrador = tmp_path / CARPETA_BORRADORES / "murray-rothbard.md"
    post = _frontmatter_de_borrador(borrador.read_text(encoding="utf-8"))
    assert post["entidad"] == "Murray Rothbard"
    assert post["candidatos_propuestos"] == ["Charles Murray", "Murray Rothbard"]


def test_procesar_cola_candidato_unico_registra_lista_vacia(tmp_path: Path) -> None:
    _escribir_cola(tmp_path, "- [ ] [autor] Ada Lovelace\n")
    llm = FakeLLM(_resolucion("Ada Lovelace", ["Ada Lovelace"]), _borrador())
    resultado = procesar_cola(tmp_path, llm=llm)
    assert resultado.procesados == 1
    post = _frontmatter_de_borrador(
        (tmp_path / CARPETA_BORRADORES / "ada-lovelace.md").read_text(encoding="utf-8")
    )
    assert post["candidatos_propuestos"] == []


def test_procesar_cola_sin_candidatos_registra_lista_vacia(tmp_path: Path) -> None:
    _escribir_cola(tmp_path, "- [ ] [autor] Ada Lovelace\n")
    llm = FakeLLM(_resolucion("Ada Lovelace", []), _borrador())
    resultado = procesar_cola(tmp_path, llm=llm)
    assert resultado.procesados == 1
    post = _frontmatter_de_borrador(
        (tmp_path / CARPETA_BORRADORES / "ada-lovelace.md").read_text(encoding="utf-8")
    )
    assert post["candidatos_propuestos"] == []


def test_procesar_cola_confianza_alta_multi_candidato_registra_todos(tmp_path: Path) -> None:
    _escribir_cola(tmp_path, "- [ ] [autor] Murray\n")
    llm = FakeLLM(
        _resolucion("Murray Rothbard", ["Charles Murray", "Murray Rothbard"], "alta"),
        _borrador(),
    )
    resultado = procesar_cola(tmp_path, llm=llm, interactivo=True, elegir_candidato=lambda *_: None)
    assert resultado.procesados == 1
    assert len(llm.prompts) == 2  # sin prompt de desambiguación
    post = _frontmatter_de_borrador(
        (tmp_path / CARPETA_BORRADORES / "murray-rothbard.md").read_text(encoding="utf-8")
    )
    assert post["entidad"] == "Murray Rothbard"
    assert post["candidatos_propuestos"] == ["Charles Murray", "Murray Rothbard"]


def test_procesar_cola_dedupe_candidatos_con_normalizacion_compartida(
    tmp_path: Path,
) -> None:
    # "Murray N. Rothbard" y "Murray Rothbard" comparten clave normalizar_autor;
    # el canónico conserva la primera aparición y cuenta como un solo candidato.
    _escribir_cola(tmp_path, "- [ ] [autor] Murray\n")
    vistos: list[list[str]] = []

    def elegir(_entidad: str, candidatos: list[str]) -> str:
        vistos.append(list(candidatos))
        return candidatos[1]

    llm = FakeLLM(
        _resolucion(
            "",
            ["Murray N. Rothbard", "Murray Rothbard", "Charles Murray"],
            "baja",
        ),
        _borrador(),
    )
    resultado = procesar_cola(tmp_path, llm=llm, interactivo=True, elegir_candidato=elegir)
    assert resultado.procesados == 1
    assert vistos == [["Murray N. Rothbard", "Charles Murray"]]
    post = _frontmatter_de_borrador(
        (tmp_path / CARPETA_BORRADORES / "charles-murray.md").read_text(encoding="utf-8")
    )
    assert post["candidatos_propuestos"] == ["Murray N. Rothbard", "Charles Murray"]


def test_procesar_cola_colision_borrador_no_sobrescribe(tmp_path: Path) -> None:
    hoy = date.today().isoformat()
    _escribir_cola(tmp_path, "- [ ] [autor] Ada Lovelace\n")
    ruta = tmp_path / CARPETA_BORRADORES / "ada-lovelace.md"
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text("BORRADOR CURADO\n", encoding="utf-8")
    llm = FakeLLM(_resolucion("Ada Lovelace"))
    resultado = procesar_cola(tmp_path, llm=llm)
    assert resultado.procesados == 1
    assert len(llm.prompts) == 1  # no hubo fase 2
    assert ruta.read_text(encoding="utf-8") == "BORRADOR CURADO\n"
    assert (tmp_path / ARCHIVO_COLA).read_text(encoding="utf-8") == (
        f"- [x] [autor] Ada Lovelace — procesado: {hoy} · "
        "borrador: _meta/queue_drafts/ada-lovelace.md\n"
    )


def test_procesar_cola_fallo_contenido_se_aísla_y_continua(tmp_path: Path) -> None:
    _escribir_cola(
        tmp_path,
        "# Cola\n- [ ] [autor] Ada Lovelace\n- [ ] [concepto] Entropía\n",
    )
    llm = FakeLLM(
        "esto no es json",
        _resolucion("Entropía"),
        _borrador("Medida del desorden."),
    )
    resultado = procesar_cola(tmp_path, llm=llm)
    assert resultado.errores == 1
    assert resultado.procesados == 1
    error_file = tmp_path / CARPETA_ERRORES / "ada-lovelace.md"
    assert error_file.read_text(encoding="utf-8") == "esto no es json"
    cola = (tmp_path / ARCHIVO_COLA).read_text(encoding="utf-8")
    assert "- [ ] [autor] Ada Lovelace — estado: error · detalle:" in cola
    assert "- [x] [concepto] Entropía — procesado:" in cola
    assert cola.startswith("# Cola\n")


def test_procesar_cola_fallo_infraestructura_aborta_y_deja_pendiente(tmp_path: Path) -> None:
    _escribir_cola(
        tmp_path,
        "- [ ] [autor] Ada Lovelace\n- [ ] [concepto] Entropía\n",
    )
    with pytest.raises(ErrorInfraestructuraLLM, match="Ollama"):
        procesar_cola(tmp_path, llm=FallaInfraLLM())
    assert (tmp_path / ARCHIVO_COLA).read_text(encoding="utf-8") == (
        "- [ ] [autor] Ada Lovelace\n- [ ] [concepto] Entropía\n"
    )


def test_procesar_cola_idempotente(tmp_path: Path) -> None:
    _escribir_cola(tmp_path, "- [ ] [autor] Ada Lovelace\n")
    llm = FakeLLM(_resolucion("Ada Lovelace"), _borrador())
    primero = procesar_cola(tmp_path, llm=llm)
    contenido = (tmp_path / ARCHIVO_COLA).read_text(encoding="utf-8")
    segundo = procesar_cola(tmp_path, llm=FakeLLM())
    assert primero.procesados == 1
    assert segundo.items == ()
    assert (tmp_path / ARCHIVO_COLA).read_text(encoding="utf-8") == contenido


def test_renderizar_aviso_frameworks() -> None:
    assert renderizar_aviso("none") == AVISO_GENERICO
    assert renderizar_aviso("fjhsb") == AVISO_FJHSB
    assert renderizar_aviso("fjhsb", no_compliance=True) == ""
    assert renderizar_aviso("custom", "Aviso propio") == "<!--\n  Aviso propio\n-->"
    with pytest.raises(ValueError):
        renderizar_aviso("custom", "Aviso --> roto")
    with pytest.raises(ValueError):
        renderizar_aviso("desconocido")


def test_procesar_cola_no_compliance_y_custom(tmp_path: Path) -> None:
    _escribir_cola(tmp_path, "- [ ] [concepto] Entropía\n")
    procesar_cola(
        tmp_path,
        llm=FakeLLM(_resolucion("Entropía"), _borrador()),
        framework="custom",
        custom_notice="Aviso de la organización",
        no_compliance=True,
    )
    borrador = (tmp_path / CARPETA_BORRADORES / "entropia.md").read_text(encoding="utf-8")
    cuerpo = _cuerpo_de_borrador(borrador)
    assert "<!--" not in cuerpo
    assert cuerpo.startswith("## Resumen\n")


# --- Eliminación y limpieza ---
# Spec: openspec/changes/add-queue-remove-clear/specs/core-queue/spec.md


@pytest.mark.parametrize("indice", [0, -1, 3, 99])
def test_eliminar_item_indice_fuera_de_rango(tmp_path: Path, indice: int) -> None:
    contenido = "# Cola\n\n- [ ] [autor] Ada\n- [ ] [autor] David\n"
    ruta = _escribir_cola(tmp_path, contenido)

    with pytest.raises(ValueError, match="fuera de rango"):
        eliminar_item(tmp_path, indice)

    assert ruta.read_text(encoding="utf-8") == contenido


def test_eliminar_item_respeta_indice_1_based_y_preserva_byte_a_byte(tmp_path: Path) -> None:
    contenido = (
        "# Cola de intenciones\n"
        "\n"
        "# comentario uno\n"
        "- [ ] [autor] Ada\n"
        "\n"
        "- [x] [autor] David — procesado: 2026-12-29 · borrador: _meta/queue_drafts/david.md\n"
        "# comentario dos\n"
        "- [ ] [concepto] Entropía\n"
    )
    ruta = _escribir_cola(tmp_path, contenido)

    eliminado = eliminar_item(tmp_path, 2)

    assert eliminado.entidad == "David"
    assert ruta.read_text(encoding="utf-8") == (
        "# Cola de intenciones\n"
        "\n"
        "# comentario uno\n"
        "- [ ] [autor] Ada\n"
        "\n"
        "# comentario dos\n"
        "- [ ] [concepto] Entropía\n"
    )
    assert [i.entidad for i in leer_items(tmp_path)] == ["Ada", "Entropía"]


def test_eliminar_item_no_toca_borradores_ni_perfiles(tmp_path: Path) -> None:
    _escribir_cola(tmp_path, "# Cola\n\n- [ ] [autor] David\n")
    borrador = tmp_path / CARPETA_BORRADORES / "david.md"
    error = tmp_path / CARPETA_ERRORES / "david.md"
    perfil = tmp_path / META_PERFILES / "david.md"
    for ruta in (borrador, error, perfil):
        ruta.parent.mkdir(parents=True, exist_ok=True)
        ruta.write_text("CONTENIDO CURADO\n", encoding="utf-8")

    eliminar_item(tmp_path, 1)

    assert (tmp_path / ARCHIVO_COLA).read_text(encoding="utf-8") == "# Cola\n\n"
    for ruta in (borrador, error, perfil):
        assert ruta.read_text(encoding="utf-8") == "CONTENIDO CURADO\n"


def test_limpiar_cola_filtra_por_estado_y_preserva_no_objetivo(tmp_path: Path) -> None:
    contenido = (
        "# Cola\n"
        "# comentario\n"
        "- [ ] [autor] Ada\n"
        "- [x] [autor] David — procesado: 2026-12-29 · borrador: _meta/queue_drafts/david.md\n"
        "- [x] [obra] El capital — estado: ya_existe · procesado: 2026-12-29\n"
        "- [ ] [concepto] Foo — estado: error · detalle: JSON inválido\n"
        "- [ ] [autor] Murray — estado: necesita_clarificación · candidatos: Charles Murray, Murray Rothbard\n"
    )
    ruta = _escribir_cola(tmp_path, contenido)

    eliminados = limpiar_cola(tmp_path, ("procesado", "ya_existe"))

    assert eliminados == 2
    assert ruta.read_text(encoding="utf-8") == (
        "# Cola\n"
        "# comentario\n"
        "- [ ] [autor] Ada\n"
        "- [ ] [concepto] Foo — estado: error · detalle: JSON inválido\n"
        "- [ ] [autor] Murray — estado: necesita_clarificación · candidatos: Charles Murray, Murray Rothbard\n"
    )


def test_limpiar_cola_errores_y_all(tmp_path: Path) -> None:
    contenido = (
        "- [ ] [autor] Ada\n"
        "- [ ] [concepto] Foo — estado: error · detalle: JSON inválido\n"
    )
    ruta = _escribir_cola(tmp_path, contenido)

    assert limpiar_cola(tmp_path, ("error",)) == 1
    assert ruta.read_text(encoding="utf-8") == "- [ ] [autor] Ada\n"
    assert limpiar_cola(tmp_path) == 1
    assert ruta.read_text(encoding="utf-8") == ""


def test_limpiar_cola_sin_coincidencias_no_escribe(tmp_path: Path) -> None:
    contenido = "# Cola\n\n- [ ] [autor] Ada\n"
    ruta = _escribir_cola(tmp_path, contenido)

    assert limpiar_cola(tmp_path, ("error",)) == 0
    assert ruta.read_text(encoding="utf-8") == contenido


def test_limpiar_cola_no_toca_borradores_ni_perfiles(tmp_path: Path) -> None:
    _escribir_cola(tmp_path, "- [x] [autor] David — procesado: 2026-12-29 · borrador: _meta/queue_drafts/david.md\n")
    borrador = tmp_path / CARPETA_BORRADORES / "david.md"
    perfil = tmp_path / META_PERFILES / "david.md"
    for ruta in (borrador, perfil):
        ruta.parent.mkdir(parents=True, exist_ok=True)
        ruta.write_text("CURADO\n", encoding="utf-8")

    assert limpiar_cola(tmp_path, ("procesado", "ya_existe")) == 1

    assert (tmp_path / ARCHIVO_COLA).read_text(encoding="utf-8") == ""
    assert borrador.read_text(encoding="utf-8") == "CURADO\n"
    assert perfil.read_text(encoding="utf-8") == "CURADO\n"


def test_limpiar_cola_estado_invalido(tmp_path: Path) -> None:
    _escribir_cola(tmp_path, "- [ ] [autor] Ada\n")

    with pytest.raises(ValueError, match="Estado"):
        limpiar_cola(tmp_path, ("inexistente",))
