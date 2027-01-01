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


# --- queue retype (add-queue-retype) ---


def _snapshot_dir(ruta: Path) -> dict[str, bytes]:
    if not ruta.is_dir():
        return {}
    return {str(p.relative_to(ruta)): p.read_bytes() for p in sorted(ruta.rglob("*")) if p.is_file()}


def test_cambiar_tipo_happy_path_edicion_minima(tmp_path: Path) -> None:
    cola = tmp_path / "_meta/queue.md"
    cola.parent.mkdir(parents=True, exist_ok=True)
    original = "# Cola de intenciones\n\n# comentario\n\n- [ ] [autor] Charles Murray — contexto: anarcocapitalismo, propiedad\n- [ ] [obra] Otra cosa\n"
    cola.write_text(original, encoding="utf-8")

    from core.queue import cambiar_tipo
    res = cambiar_tipo(tmp_path, indice=1, nuevo_tipo="concepto")

    assert res.tipo_anterior == "autor"
    assert res.tipo_nuevo == "concepto"
    assert res.entidad == "Charles Murray"
    assert res.duplicado_linea is None
    texto = cola.read_text(encoding="utf-8")
    lineas = texto.splitlines()
    assert lineas[0] == "# Cola de intenciones"
    assert lineas[2] == "# comentario"
    assert lineas[4] == "- [ ] [concepto] Charles Murray — contexto: anarcocapitalismo, propiedad"
    assert lineas[5] == "- [ ] [obra] Otra cosa"
    # resto de la línea byte-idéntico salvo token
    assert "anarcocapitalismo, propiedad" in lineas[4]


def test_cambiar_tipo_indice_fuera_de_rango(tmp_path: Path) -> None:
    cola = tmp_path / "_meta/queue.md"
    cola.parent.mkdir(parents=True, exist_ok=True)
    cola.write_text("# Cola de intenciones\n\n- [ ] [autor] Ada\n", encoding="utf-8")
    from core.queue import cambiar_tipo

    for indice in (0, -1, 2):
        before = cola.read_text(encoding="utf-8")
        try:
            cambiar_tipo(tmp_path, indice=indice, nuevo_tipo="obra")
            assert False, "debió fallar"
        except ValueError as exc:
            assert "Índice" in str(exc)
            assert "1 ítem(s)" in str(exc)
        assert cola.read_text(encoding="utf-8") == before


def test_cambiar_tipo_cola_vacia_o_ausente(tmp_path: Path) -> None:
    from core.queue import cambiar_tipo
    try:
        cambiar_tipo(tmp_path, indice=1, nuevo_tipo="autor")
        assert False
    except ValueError as exc:
        assert "0 ítem(s)" in str(exc)


def test_cambiar_tipo_mismo_tipo_no_escribe(tmp_path: Path) -> None:
    cola = tmp_path / "_meta/queue.md"
    cola.parent.mkdir(parents=True, exist_ok=True)
    original = "- [ ] [autor] Ada Lovelace — contexto: pionera\n"
    cola.write_text(original, encoding="utf-8")
    from core.queue import cambiar_tipo
    res = cambiar_tipo(tmp_path, indice=1, nuevo_tipo="autor")
    assert res.tipo_anterior == "autor"
    assert res.tipo_nuevo == "autor"
    assert res.duplicado_linea is None
    assert cola.read_text(encoding="utf-8") == original


def test_cambiar_tipo_tipo_invalido(tmp_path: Path) -> None:
    cola = tmp_path / "_meta/queue.md"
    cola.parent.mkdir(parents=True, exist_ok=True)
    cola.write_text("- [ ] [autor] Ada\n", encoding="utf-8")
    from core.queue import cambiar_tipo
    try:
        cambiar_tipo(tmp_path, indice=1, nuevo_tipo="revista")
        assert False
    except ValueError as exc:
        assert "autor, obra, concepto" in str(exc)


def test_cambiar_tipo_obra_a_autor_elimina_meta_y_roundtrip(tmp_path: Path) -> None:
    cola = tmp_path / "_meta/queue.md"
    cola.parent.mkdir(parents=True, exist_ok=True)
    original = "- [x] [obra] La ética de la libertad — autor: Murray Rothbard · estado: ya_existe · procesado: 2026-01-01\n"
    cola.write_text(original, encoding="utf-8")
    from core.queue import cambiar_tipo, leer_items
    res = cambiar_tipo(tmp_path, indice=1, nuevo_tipo="autor")
    assert res.meta_autor_eliminada == "Murray Rothbard"
    items = leer_items(tmp_path)
    assert len(items) == 1
    it = items[0]
    assert it.tipo == "autor"
    assert it.estado == "ya_existe"
    assert it.metas.get("procesado") == "2026-01-01"
    assert "autor" not in it.metas
    # texto preserva orden/texto de metas restantes
    linea = cola.read_text(encoding="utf-8").strip()
    assert linea == "- [x] [autor] La ética de la libertad — estado: ya_existe · procesado: 2026-01-01"


def test_cambiar_tipo_autor_a_obra_solo_token(tmp_path: Path) -> None:
    cola = tmp_path / "_meta/queue.md"
    cola.parent.mkdir(parents=True, exist_ok=True)
    original = "- [ ] [autor] Ada — contexto: pionera\n"
    cola.write_text(original, encoding="utf-8")
    from core.queue import cambiar_tipo, leer_items
    cambiar_tipo(tmp_path, indice=1, nuevo_tipo="obra")
    assert cola.read_text(encoding="utf-8") == "- [ ] [obra] Ada — contexto: pionera\n"
    assert leer_items(tmp_path)[0].tipo == "obra"


def test_cambiar_tipo_procesado_preserva_borrador_y_no_toca_draft(tmp_path: Path) -> None:
    cola = tmp_path / "_meta/queue.md"
    cola.parent.mkdir(parents=True, exist_ok=True)
    cola.write_text("- [x] [autor] Ada — procesado: 2026-01-01 · borrador: _meta/queue_drafts/ada.md\n", encoding="utf-8")
    draft = tmp_path / "_meta/queue_drafts/ada.md"
    draft.parent.mkdir(parents=True, exist_ok=True)
    draft.write_text("contenido original\n", encoding="utf-8")
    from core.queue import cambiar_tipo, leer_items
    cambiar_tipo(tmp_path, indice=1, nuevo_tipo="concepto")
    it = leer_items(tmp_path)[0]
    assert it.tipo == "concepto"
    assert it.metas.get("borrador") == "_meta/queue_drafts/ada.md"
    assert it.metas.get("procesado") == "2026-01-01"
    assert draft.read_text(encoding="utf-8") == "contenido original\n"


def test_cambiar_tipo_duplicado_activo_no_escribe(tmp_path: Path) -> None:
    cola = tmp_path / "_meta/queue.md"
    cola.parent.mkdir(parents=True, exist_ok=True)
    original = (
        "# Cola de intenciones\n\n"
        "- [ ] [autor] Murray Rothbard — contexto: a\n"
        "- [ ] [concepto] Murray Rothbard — contexto: b\n"
    )
    cola.write_text(original, encoding="utf-8")
    from core.queue import cambiar_tipo
    res = cambiar_tipo(tmp_path, indice=1, nuevo_tipo="concepto")
    assert res.duplicado_linea is not None
    assert "[concepto] Murray Rothbard" in res.duplicado_linea
    assert cola.read_text(encoding="utf-8") == original


def test_cambiar_tipo_duplicado_necesita_clarificacion(tmp_path: Path) -> None:
    cola = tmp_path / "_meta/queue.md"
    cola.parent.mkdir(parents=True, exist_ok=True)
    original = (
        "- [ ] [autor] Murray Rothbard\n"
        "- [ ] [concepto] Murray Rothbard — estado: necesita_clarificación · candidatos: Murray Rothbard, Murray N. Rothbard\n"
    )
    cola.write_text(original, encoding="utf-8")
    from core.queue import cambiar_tipo
    res = cambiar_tipo(tmp_path, indice=1, nuevo_tipo="concepto")
    assert res.duplicado_linea is not None
    assert cola.read_text(encoding="utf-8") == original


@pytest.mark.parametrize(
    "linea,estado_esperado",
    [
        ("- [ ] [autor] Ada — contexto: x", "pendiente"),
        ("- [ ] [autor] Ada — contexto: x · estado: necesita_clarificación · candidatos: A, B", "necesita_clarificación"),
        ("- [ ] [autor] Ada — contexto: x · estado: error · detalle: boom", "error"),
        ("- [x] [autor] Ada — procesado: 2026-01-01 · borrador: _meta/queue_drafts/ada.md", "procesado"),
        ("- [x] [autor] Ada — estado: ya_existe · procesado: 2026-01-01", "ya_existe"),
    ],
)
def test_cambiar_tipo_funciona_en_5_estados(tmp_path: Path, linea: str, estado_esperado: str) -> None:
    cola = tmp_path / "_meta/queue.md"
    cola.parent.mkdir(parents=True, exist_ok=True)
    cola.write_text(linea + "\n", encoding="utf-8")
    from core.queue import cambiar_tipo, leer_items
    res = cambiar_tipo(tmp_path, indice=1, nuevo_tipo="concepto")
    assert res.estado == estado_esperado
    assert res.duplicado_linea is None
    items = leer_items(tmp_path)
    assert len(items) == 1
    assert items[0].tipo == "concepto"
    assert items[0].estado == estado_esperado


def test_cambiar_tipo_no_toca_drafts_ni_perfiles(tmp_path: Path) -> None:
    cola = tmp_path / "_meta/queue.md"
    cola.parent.mkdir(parents=True, exist_ok=True)
    cola.write_text("- [ ] [autor] Ada\n", encoding="utf-8")
    drafts = tmp_path / "_meta/queue_drafts"
    perfiles = tmp_path / "_meta/perfiles"
    drafts.mkdir(parents=True)
    perfiles.mkdir(parents=True)
    (drafts / "x.md").write_text("draft\n", encoding="utf-8")
    (perfiles / "y.md").write_text("perfil\n", encoding="utf-8")
    before_d = _snapshot_dir(drafts)
    before_p = _snapshot_dir(perfiles)
    from core.queue import cambiar_tipo
    cambiar_tipo(tmp_path, indice=1, nuevo_tipo="concepto")
    assert _snapshot_dir(drafts) == before_d
    assert _snapshot_dir(perfiles) == before_p


def test_cambiar_tipo_preserva_lineas_no_objetivo_byte_a_byte(tmp_path: Path) -> None:
    cola = tmp_path / "_meta/queue.md"
    cola.parent.mkdir(parents=True, exist_ok=True)
    original = (
        "# Cola de intenciones\n"
        "\n"
        "  \n"
        "# comentario\n"
        "- [ ] [autor] Primero — contexto: a, b\n"
        "- [ ] [obra] Segundo — autor: Alguien\n"
    )
    cola.write_text(original, encoding="utf-8")
    from core.queue import cambiar_tipo
    cambiar_tipo(tmp_path, indice=2, nuevo_tipo="concepto")
    lineas = cola.read_text(encoding="utf-8").splitlines()
    assert lineas[0] == "# Cola de intenciones"
    assert lineas[1] == ""
    assert lineas[2] == "  "
    assert lineas[3] == "# comentario"
    assert lineas[4] == "- [ ] [autor] Primero — contexto: a, b"  # byte-idéntica
    # obra->concepto: el tipo cambia y la meta autor se elimina (gramática: autor solo en obra)
    assert lineas[5] == "- [ ] [concepto] Segundo"


def test_cambiar_tipo_obra_a_concepto_elimina_meta_autor_por_gramatica(tmp_path: Path) -> None:
    """Gramática: 'autor' meta solo válida en obra; al salir de obra se elimina."""
    cola = tmp_path / "_meta/queue.md"
    cola.parent.mkdir(parents=True, exist_ok=True)
    cola.write_text("- [ ] [obra] Libro — autor: Alguien · contexto: x\n", encoding="utf-8")
    from core.queue import cambiar_tipo, leer_items
    res = cambiar_tipo(tmp_path, indice=1, nuevo_tipo="concepto")
    assert res.meta_autor_eliminada == "Alguien"
    items = leer_items(tmp_path)
    assert len(items) == 1
    assert items[0].tipo == "concepto"
    assert "autor" not in items[0].metas
    assert items[0].metas.get("contexto") == "x"


def test_cambiar_tipo_linea_malformada_falla_sin_escribir(tmp_path: Path) -> None:
    cola = tmp_path / "_meta/queue.md"
    cola.parent.mkdir(parents=True, exist_ok=True)
    original = "- [ ] [autor] Ada\n- [ ] rota sin tipo\n"
    cola.write_text(original, encoding="utf-8")
    from core.queue import cambiar_tipo
    try:
        cambiar_tipo(tmp_path, indice=1, nuevo_tipo="concepto")
        assert False
    except ValueError as exc:
        assert "Línea" in str(exc)
    assert cola.read_text(encoding="utf-8") == original
