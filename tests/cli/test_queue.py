"""Tests CLI de ``oc queue``.

Spec: openspec/changes/add-queue-command/specs/cli-layer/spec.md
Spec: openspec/changes/fix-queue-candidatos/specs/core-queue/spec.md
"""

from __future__ import annotations

import json
import sys
from datetime import date
from pathlib import Path

import pytest
import yaml
from typer.testing import CliRunner

from cli.config import AppConfig, load_config
from cli.main import app
from core.queue import AVISO_FJHSB, AVISO_GENERICO, ARCHIVO_COLA, CARPETA_BORRADORES, CARPETA_ERRORES
from schemas.perfil import PerfilDraft


class FakeLLM:
    """Devuelve respuestas en orden; registra prompts y llamadas."""

    def __init__(self, *respuestas: str, falla: bool = False):
        self.respuestas = list(respuestas)
        self.prompts: list[str] = []
        self.falla = falla

    def generar(self, prompt: str) -> str:
        self.prompts.append(prompt)
        if self.falla:
            raise ValueError("No se pudo contactar con Ollama en http://localhost:11434")
        if not self.respuestas:
            raise AssertionError("El test no previó suficientes respuestas del LLM")
        return self.respuestas.pop(0)


@pytest.fixture
def runner() -> CliRunner:
    return CliRunner()


@pytest.fixture(autouse=True)
def _columnas(monkeypatch):
    monkeypatch.setenv("COLUMNS", "200")


@pytest.fixture
def proyecto(tmp_path: Path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    return tmp_path


def _init(runner: CliRunner):
    return runner.invoke(app, ["init"])


def _parchear_llm(monkeypatch, llm: FakeLLM) -> None:
    monkeypatch.setattr("cli.main.crear_llm", lambda config: llm)


def _resolucion(entidad: str, candidatos: list[str] | None = None, confianza: str = "alta") -> str:
    return json.dumps(
        {
            "entidad_resuelta": entidad,
            "candidatos": candidatos if candidatos is not None else [entidad],
            "confianza": confianza,
        },
        ensure_ascii=False,
    )


def _borrador(resumen: str = "Borrador preliminar.") -> str:
    return json.dumps(
        {
            "resumen": resumen,
            "ideas_clave": ["Idea uno"],
            "obras": [{"titulo": "Obra"}],
            "variantes": [],
        },
        ensure_ascii=False,
    )


def _escribir_cola(proyecto: Path, texto: str) -> Path:
    ruta = proyecto / ARCHIVO_COLA
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(texto, encoding="utf-8")
    return ruta


def _cuerpo_de_borrador(texto: str) -> str:
    return texto.split("---\n", 2)[2].lstrip("\n")


def _escribir_compliance(proyecto: Path, texto: str) -> None:
    ruta = proyecto / "config.yaml"
    datos = yaml.safe_load(ruta.read_text(encoding="utf-8"))
    datos["compliance"] = yaml.safe_load(texto)
    ruta.write_text(yaml.safe_dump(datos, sort_keys=False, allow_unicode=True), encoding="utf-8")


# --- add ---


def test_add_apende_item_pendiente_sin_config_ni_llm(runner, proyecto, monkeypatch):
    _init(runner)
    (proyecto / "config.yaml").unlink()
    _parchear_llm(monkeypatch, FakeLLM(falla=True))

    r = runner.invoke(app, ["queue", "add", "Charles Murray", "--tipo", "autor"])

    assert r.exit_code == 0
    assert "✓ Añadido a la cola" in r.output
    assert (proyecto / ARCHIVO_COLA).read_text(encoding="utf-8").endswith(
        "- [ ] [autor] Charles Murray\n"
    )


def test_add_obra_con_autor_y_contexto(runner, proyecto):
    _init(runner)

    r = runner.invoke(
        app,
        [
            "queue",
            "add",
            "El apogeo del capitalismo",
            "--tipo",
            "obra",
            "--autor",
            "Werner Sombart",
            "--contexto",
            "edición alemana",
        ],
    )

    assert r.exit_code == 0
    assert "- [ ] [obra] El apogeo del capitalismo — contexto: edición alemana · autor: Werner Sombart\n" in (
        proyecto / ARCHIVO_COLA
    ).read_text(encoding="utf-8")


def test_add_duplicado_aviso_amarillo_y_exit_0(runner, proyecto):
    _init(runner)
    assert runner.invoke(app, ["queue", "add", "Charles Murray"]).exit_code == 0
    antes = (proyecto / ARCHIVO_COLA).read_bytes()

    r = runner.invoke(app, ["queue", "add", "CHARLES  MURRAY"])

    assert r.exit_code == 0
    assert "Aviso:" in r.output
    assert (proyecto / ARCHIVO_COLA).read_bytes() == antes


@pytest.mark.parametrize(
    "linea",
    [
        "- [x] [autor] Charles Murray — procesado: 2026-12-29 · borrador: _meta/queue_drafts/charles-murray.md",
        "- [x] [autor] Charles Murray — estado: ya_existe · procesado: 2026-12-29",
        "- [ ] [autor] Charles Murray — estado: error · detalle: malformed",
    ],
)
def test_add_reencola_estado_terminal(runner, proyecto, linea):
    _init(runner)
    _escribir_cola(proyecto, linea + "\n")

    r = runner.invoke(app, ["queue", "add", "Charles Murray"])

    assert r.exit_code == 0
    assert len((proyecto / ARCHIVO_COLA).read_text(encoding="utf-8").splitlines()) == 2


@pytest.mark.parametrize(
    "args",
    [
        ["queue", "add", "X", "--tipo", "foo"],
        ["queue", "add", "X", "--autor", "Nadie"],
    ],
)
def test_add_flags_invalidos_exit_2(runner, proyecto, args):
    _init(runner)

    r = runner.invoke(app, args)

    assert r.exit_code == 2
    assert "Error:" in r.output


# --- list ---


def test_list_muestra_estados_y_resultados_sin_config(runner, proyecto, monkeypatch):
    _init(runner)
    (proyecto / "config.yaml").unlink()
    _parchear_llm(monkeypatch, FakeLLM(falla=True))
    hoy = date.today().isoformat()
    _escribir_cola(
        proyecto,
        "# Cola\n\n"
        "- [ ] [autor] Ada — contexto: matemática\n"
        "- [ ] [autor] Murray — estado: necesita_clarificación · candidatos: Charles Murray, Murray Rothbard\n"
        f"- [x] [concepto] Entropía — procesado: {hoy} · borrador: _meta/queue_drafts/entropia.md\n"
        f"- [x] [obra] El capital — estado: ya_existe · procesado: {hoy}\n"
        "- [ ] [concepto] Foo — estado: error · detalle: JSON inválido\n",
    )

    r = runner.invoke(app, ["queue", "list"])

    assert r.exit_code == 0
    # 6 columnas: # (índice 1-based), Tipo, Entidad, Estado, Contexto, Resultado
    lineas_tabla = [
        linea for linea in r.output.splitlines() if linea.startswith(("│", "┃"))
    ]
    cabecera = lineas_tabla[0]
    posiciones = [
        cabecera.index(nombre)
        for nombre in ("#", "Tipo", "Entidad", "Estado", "Contexto", "Resultado")
    ]
    assert posiciones == sorted(posiciones)
    filas = [linea for linea in lineas_tabla if linea.startswith("│")]
    assert len(filas) == 5
    for numero, fila in enumerate(filas, 1):
        assert fila.strip().startswith(f"│ {numero} ")
    for esperado in (
        "autor",
        "Ada",
        "matemática",
        "necesita_clarificación",
        "Charles Murray, Murray Rothbard",
        "ya_existe",
        "procesado",
        "_meta/queue_drafts/entropia.md",
        "error",
        "JSON inválido",
    ):
        assert esperado in r.output


def test_list_vacia_amarillo_exit_0(runner, proyecto):
    _init(runner)

    r = runner.invoke(app, ["queue", "list"])

    assert r.exit_code == 0
    assert "No hay items en la cola." in r.output


# --- process dry-run ---


def test_process_dry_run_lista_pendientes_sin_escribir_ni_llm(runner, proyecto, monkeypatch):
    _init(runner)
    (proyecto / "config.yaml").unlink()
    llm = FakeLLM(falla=True)
    _parchear_llm(monkeypatch, llm)
    ruta = _escribir_cola(
        proyecto,
        "- [ ] [autor] Ada Lovelace\n- [ ] [concepto] Entropía\n",
    )
    antes = ruta.read_bytes()

    r = runner.invoke(app, ["queue", "process"])

    assert r.exit_code == 1
    assert "Ada Lovelace" in r.output
    assert "Entropía" in r.output
    assert "--apply" in r.output
    assert llm.prompts == []
    assert ruta.read_bytes() == antes


def test_process_dry_run_sin_pendientes_amarillo_exit_0(runner, proyecto):
    _init(runner)
    _escribir_cola(proyecto, "- [ ] [autor] Ada — estado: error · detalle: x\n")

    r = runner.invoke(app, ["queue", "process"])

    assert r.exit_code == 0
    assert "No hay elementos pendientes en la cola." in r.output


# --- process --apply ---


def test_process_apply_requiere_config(runner, proyecto, monkeypatch):
    _init(runner)
    (proyecto / "config.yaml").unlink()
    _parchear_llm(monkeypatch, FakeLLM(falla=True))
    _escribir_cola(proyecto, "- [ ] [autor] Ada Lovelace\n")

    r = runner.invoke(app, ["queue", "process", "--apply", "--no-input"])

    assert r.exit_code == 2
    assert "Error:" in r.output
    assert "oc setup" in r.output


def test_process_apply_existente_sin_llm(runner, proyecto, monkeypatch):
    _init(runner)
    (proyecto / "_meta" / "perfiles").mkdir(parents=True, exist_ok=True)
    (proyecto / "_meta" / "perfiles" / "ada-lovelace.md").write_text(
        "---\nentidad: Ada Lovelace\ntitulo: Ada Lovelace\n---\n\nCuerpo\n",
        encoding="utf-8",
    )
    llm = FakeLLM(falla=True)
    _parchear_llm(monkeypatch, llm)
    _escribir_cola(proyecto, "- [ ] [autor] Ada Lovelace\n")

    r = runner.invoke(app, ["queue", "process", "--apply", "--no-input"])

    assert r.exit_code == 0
    assert llm.prompts == []
    assert "ya_existe" in (proyecto / ARCHIVO_COLA).read_text(encoding="utf-8")
    assert not (proyecto / CARPETA_BORRADORES).exists()


def test_process_apply_genera_borrador_valido_con_aviso_generico(runner, proyecto, monkeypatch):
    _init(runner)
    llm = FakeLLM(_resolucion("Ada Lovelace"), _borrador())
    _parchear_llm(monkeypatch, llm)
    _escribir_cola(proyecto, "- [ ] [autor] Ada Lovelace\n")

    r = runner.invoke(app, ["queue", "process", "--apply", "--no-input"])

    assert r.exit_code == 0
    ruta = proyecto / CARPETA_BORRADORES / "ada-lovelace.md"
    texto = ruta.read_text(encoding="utf-8")
    fm, cuerpo = texto.split("---\n", 2)[1:]
    datos = yaml.safe_load(fm)
    borrador = PerfilDraft.model_validate(datos)
    assert borrador.entidad == "Ada Lovelace"
    assert borrador.candidatos_propuestos == []  # resolución no ambigua (N=1)
    assert borrador.origen == "queue"
    assert borrador.estado == "pendiente_revision"
    assert AVISO_GENERICO in cuerpo
    assert "_(pendiente de oc enrich-profiles)_" in cuerpo
    assert f"procesado: {date.today().isoformat()}" in (proyecto / ARCHIVO_COLA).read_text(
        encoding="utf-8"
    )


def test_process_apply_fjhsb_y_no_compliance(runner, proyecto, monkeypatch):
    _init(runner)
    _escribir_compliance(proyecto, "framework: fjhsb\n")
    llm = FakeLLM(_resolucion("Ada Lovelace"), _borrador(), _resolucion("Entropía"), _borrador())
    _parchear_llm(monkeypatch, llm)
    _escribir_cola(proyecto, "- [ ] [autor] Ada Lovelace\n- [ ] [concepto] Entropía\n")

    r = runner.invoke(
        app, ["queue", "process", "--apply", "--no-input", "--no-compliance"]
    )

    assert r.exit_code == 0
    cuerpo_ada = _cuerpo_de_borrador(
        (proyecto / CARPETA_BORRADORES / "ada-lovelace.md").read_text(encoding="utf-8")
    )
    cuerpo_entropia = _cuerpo_de_borrador(
        (proyecto / CARPETA_BORRADORES / "entropia.md").read_text(encoding="utf-8")
    )
    assert "<!--" not in cuerpo_ada
    assert "<!--" not in cuerpo_entropia
    assert AVISO_FJHSB not in cuerpo_ada


def test_process_apply_config_fjhsb_escribe_aviso(runner, proyecto, monkeypatch):
    _init(runner)
    _escribir_compliance(proyecto, "framework: fjhsb\n")
    _parchear_llm(monkeypatch, FakeLLM(_resolucion("Ada Lovelace"), _borrador()))
    _escribir_cola(proyecto, "- [ ] [autor] Ada Lovelace\n")

    r = runner.invoke(app, ["queue", "process", "--apply", "--no-input"])

    assert r.exit_code == 0
    cuerpo = _cuerpo_de_borrador(
        (proyecto / CARPETA_BORRADORES / "ada-lovelace.md").read_text(encoding="utf-8")
    )
    assert AVISO_FJHSB in cuerpo


def test_process_apply_ambiguedad_no_input_marca_clarificacion(runner, proyecto, monkeypatch):
    _init(runner)
    llm = FakeLLM(_resolucion("", ["Charles Murray", "Murray Rothbard"], "baja"))
    _parchear_llm(monkeypatch, llm)
    _escribir_cola(proyecto, "- [ ] [autor] Murray\n")

    r = runner.invoke(app, ["queue", "process", "--apply", "--no-input"])

    assert r.exit_code == 0
    cola = (proyecto / ARCHIVO_COLA).read_text(encoding="utf-8")
    assert "necesita_clarificación" in cola
    assert "candidatos: Charles Murray, Murray Rothbard" in cola
    assert "Charles Murray, Murray Rothbard" in r.output
    assert not (proyecto / CARPETA_BORRADORES).exists()


def test_process_apply_ambiguedad_tty_pide_seleccion(runner, proyecto, monkeypatch):
    _init(runner)
    # CliRunner sustituye sys.stdin durante invoke: simulamos TTY solo en cli.main.sys
    # sin tocar el buffer real de entrada que consume Prompt.ask.
    real_sys = sys

    class _TtyStdin:
        def isatty(self) -> bool:
            return True

    class _SysProxy:
        stdin = _TtyStdin()

        def __getattr__(self, nombre):
            return getattr(real_sys, nombre)

    monkeypatch.setattr("cli.main.sys", _SysProxy())
    _parchear_llm(
        monkeypatch,
        FakeLLM(_resolucion("", ["Charles Murray", "Murray Rothbard"], "baja"), _borrador()),
    )
    _escribir_cola(proyecto, "- [ ] [autor] Murray\n")

    r = runner.invoke(app, ["queue", "process", "--apply"], input="2\n")

    assert r.exit_code == 0
    assert "Candidatos:" in r.output
    borrador = proyecto / CARPETA_BORRADORES / "murray-rothbard.md"
    assert borrador.is_file()
    fm, _cuerpo = borrador.read_text(encoding="utf-8").split("---\n", 2)[1:]
    datos = yaml.safe_load(fm)
    assert datos["entidad"] == "Murray Rothbard"
    assert datos["candidatos_propuestos"] == ["Charles Murray", "Murray Rothbard"]


def test_process_apply_error_contenido_se_aísla_y_exit_1(runner, proyecto, monkeypatch):
    _init(runner)
    _parchear_llm(
        monkeypatch,
        FakeLLM("no es json", _resolucion("Entropía"), _borrador()),
    )
    _escribir_cola(
        proyecto,
        "- [ ] [autor] Ada Lovelace\n- [ ] [concepto] Entropía\n",
    )

    r = runner.invoke(app, ["queue", "process", "--apply", "--no-input"])

    assert r.exit_code == 1
    assert (proyecto / CARPETA_ERRORES / "ada-lovelace.md").read_text(encoding="utf-8") == "no es json"
    assert "estado: error" in (proyecto / ARCHIVO_COLA).read_text(encoding="utf-8")
    assert (proyecto / CARPETA_BORRADORES / "entropia.md").is_file()


def test_process_apply_fallo_infraestructura_exit_2_deja_pendiente(runner, proyecto, monkeypatch):
    _init(runner)
    _parchear_llm(monkeypatch, FakeLLM(falla=True))
    _escribir_cola(proyecto, "- [ ] [autor] Ada Lovelace\n")

    r = runner.invoke(app, ["queue", "process", "--apply", "--no-input"])

    assert r.exit_code == 2
    assert "Error:" in r.output
    assert (proyecto / ARCHIVO_COLA).read_text(encoding="utf-8") == "- [ ] [autor] Ada Lovelace\n"


def test_process_apply_borrador_existente_no_sobrescribe(runner, proyecto, monkeypatch):
    _init(runner)
    _parchear_llm(monkeypatch, FakeLLM(_resolucion("Ada Lovelace")))
    ruta = proyecto / CARPETA_BORRADORES / "ada-lovelace.md"
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text("CURADO\n", encoding="utf-8")
    _escribir_cola(proyecto, "- [ ] [autor] Ada Lovelace\n")

    r = runner.invoke(app, ["queue", "process", "--apply", "--no-input"])

    assert r.exit_code == 0
    assert "Aviso:" in r.output
    assert "no sobrescrito" in r.output
    assert ruta.read_text(encoding="utf-8") == "CURADO\n"


# --- Errores de gramática, proyecto y compliance ---


@pytest.mark.parametrize("comando", [["add", "X"], ["list"], ["process"]])
def test_linea_malformada_exit_2(runner, proyecto, comando):
    _init(runner)
    _escribir_cola(proyecto, "- [ ] [autor] Ada\nesto no es una línea válida\n")

    r = runner.invoke(app, ["queue", *comando])

    assert r.exit_code == 2
    assert "Error:" in r.output
    assert "Línea 2" in r.output


@pytest.mark.parametrize("comando", [["add", "X"], ["list"], ["process"]])
def test_proyecto_no_inicializado_exit_2(runner, proyecto, comando):
    r = runner.invoke(app, ["queue", *comando])

    assert r.exit_code == 2
    assert "Error:" in r.output
    assert "oc init" in r.output


def test_edge_custom_notice_con_flecha_cierra_exit_2(runner, proyecto, monkeypatch):
    _init(runner)
    _escribir_compliance(proyecto, 'framework: custom\ncustom_notice: "Aviso --> roto"\n')
    _parchear_llm(monkeypatch, FakeLLM(falla=True))
    _escribir_cola(proyecto, "- [ ] [autor] Ada Lovelace\n")

    r = runner.invoke(app, ["queue", "process", "--apply", "--no-input"])

    assert r.exit_code == 2
    assert "Error:" in r.output
    assert "-->" in r.output


def test_edge_compliance_vacio_default_none(runner, proyecto, monkeypatch):
    _init(runner)
    _escribir_compliance(proyecto, "")
    _parchear_llm(monkeypatch, FakeLLM(_resolucion("Ada Lovelace"), _borrador()))
    _escribir_cola(proyecto, "- [ ] [autor] Ada Lovelace\n")

    config = load_config()
    assert isinstance(config, AppConfig)
    assert config.compliance.framework == "none"

    r = runner.invoke(app, ["queue", "process", "--apply", "--no-input"])

    assert r.exit_code == 0
    cuerpo = _cuerpo_de_borrador(
        (proyecto / CARPETA_BORRADORES / "ada-lovelace.md").read_text(encoding="utf-8")
    )
    assert AVISO_GENERICO in cuerpo


def test_process_apply_cumplimiento_custom(runner, proyecto, monkeypatch):
    _init(runner)
    _escribir_compliance(proyecto, 'framework: custom\ncustom_notice: "Uso interno"\n')
    _parchear_llm(monkeypatch, FakeLLM(_resolucion("Ada Lovelace"), _borrador()))
    _escribir_cola(proyecto, "- [ ] [autor] Ada Lovelace\n")

    r = runner.invoke(app, ["queue", "process", "--apply", "--no-input"])

    assert r.exit_code == 0
    cuerpo = _cuerpo_de_borrador(
        (proyecto / CARPETA_BORRADORES / "ada-lovelace.md").read_text(encoding="utf-8")
    )
    assert "<!--\n  Uso interno\n-->" in cuerpo


def test_edge_framework_invalido_exit_2(runner, proyecto):
    _init(runner)
    _escribir_compliance(proyecto, "framework: desconocido\n")

    r = runner.invoke(app, ["queue", "list"])

    assert r.exit_code == 0  # list no carga config
    r = runner.invoke(app, ["queue", "process", "--apply", "--no-input"])

    assert r.exit_code == 2
    assert "Error:" in r.output


# --- remove / clear ---
# Spec: openspec/changes/add-queue-remove-clear/specs/cli-layer/spec.md


def _simular_tty(monkeypatch) -> None:
    """CliRunner sustituye sys.stdin: simulamos TTY solo en cli.main.sys."""
    real_sys = sys

    class _TtyStdin:
        def isatty(self) -> bool:
            return True

    class _SysProxy:
        stdin = _TtyStdin()

        def __getattr__(self, nombre):
            return getattr(real_sys, nombre)

    monkeypatch.setattr("cli.main.sys", _SysProxy())


def test_remove_elimina_indice_y_preserva_resto(runner, proyecto, monkeypatch):
    _init(runner)
    (proyecto / "config.yaml").unlink()
    _parchear_llm(monkeypatch, FakeLLM(falla=True))
    contenido = (
        "# Cola de intenciones\n\n"
        "- [ ] [autor] Ada\n"
        "- [ ] [autor] David\n"
        "- [ ] [concepto] Entropía\n"
    )
    _escribir_cola(proyecto, contenido)

    r = runner.invoke(app, ["queue", "remove", "2"])

    assert r.exit_code == 0
    assert "✓ Eliminado: [autor] David" in r.output
    assert (proyecto / ARCHIVO_COLA).read_text(encoding="utf-8") == (
        "# Cola de intenciones\n\n"
        "- [ ] [autor] Ada\n"
        "- [ ] [concepto] Entropía\n"
    )


@pytest.mark.parametrize("indice", ["0", "99", "abc"])
def test_remove_indice_invalido_exit_2(runner, proyecto, indice):
    _init(runner)
    contenido = "- [ ] [autor] Ada\n"
    _escribir_cola(proyecto, contenido)

    r = runner.invoke(app, ["queue", "remove", indice])

    assert r.exit_code == 2
    assert "Error:" in r.output
    assert (proyecto / ARCHIVO_COLA).read_text(encoding="utf-8") == contenido


def test_remove_no_toca_borradores_ni_perfiles(runner, proyecto):
    _init(runner)
    _escribir_cola(proyecto, "- [ ] [autor] David\n")
    borrador = proyecto / CARPETA_BORRADORES / "david.md"
    perfil = proyecto / "_meta" / "perfiles" / "david.md"
    for ruta in (borrador, perfil):
        ruta.parent.mkdir(parents=True, exist_ok=True)
        ruta.write_text("CURADO\n", encoding="utf-8")

    r = runner.invoke(app, ["queue", "remove", "1"])

    assert r.exit_code == 0
    assert borrador.read_text(encoding="utf-8") == "CURADO\n"
    assert perfil.read_text(encoding="utf-8") == "CURADO\n"


def test_clear_sin_flags_o_multiples_flags_exit_2(runner, proyecto):
    _init(runner)
    contenido = "- [ ] [autor] Ada\n"
    _escribir_cola(proyecto, contenido)

    for args in (["queue", "clear"], ["queue", "clear", "--processed", "--errors"]):
        r = runner.invoke(app, args)
        assert r.exit_code == 2
        assert "Error:" in r.output
        for flag in ("--all", "--processed", "--errors"):
            assert flag in r.output
    assert (proyecto / ARCHIVO_COLA).read_text(encoding="utf-8") == contenido


def test_clear_processed_no_pide_confirmacion_y_preserva_resto(runner, proyecto, monkeypatch):
    _init(runner)
    (proyecto / "config.yaml").unlink()
    _parchear_llm(monkeypatch, FakeLLM(falla=True))
    hoy = date.today().isoformat()
    contenido = (
        "# Cola\n"
        "- [ ] [autor] Ada\n"
        f"- [x] [autor] David — procesado: {hoy} · borrador: _meta/queue_drafts/david.md\n"
        f"- [x] [obra] El capital — estado: ya_existe · procesado: {hoy}\n"
        "- [ ] [concepto] Foo — estado: error · detalle: x\n"
    )
    _escribir_cola(proyecto, contenido)

    r = runner.invoke(app, ["queue", "clear", "--processed"])

    assert r.exit_code == 0
    assert "✓ 2 ítem(s) eliminados" in r.output
    assert (proyecto / ARCHIVO_COLA).read_text(encoding="utf-8") == (
        "# Cola\n"
        "- [ ] [autor] Ada\n"
        "- [ ] [concepto] Foo — estado: error · detalle: x\n"
    )


def test_clear_errors_solo_elimina_errores(runner, proyecto):
    _init(runner)
    _escribir_cola(
        proyecto,
        "- [ ] [autor] Ada\n"
        "- [ ] [concepto] Foo — estado: error · detalle: JSON inválido\n",
    )

    r = runner.invoke(app, ["queue", "clear", "--errors"])

    assert r.exit_code == 0
    assert (proyecto / ARCHIVO_COLA).read_text(encoding="utf-8") == "- [ ] [autor] Ada\n"


def test_clear_all_tty_aceptado_muestra_total_y_pendientes(runner, proyecto, monkeypatch):
    _init(runner)
    _simular_tty(monkeypatch)
    hoy = date.today().isoformat()
    _escribir_cola(
        proyecto,
        "# Cola\n"
        "- [ ] [autor] Ada\n"
        "- [ ] [autor] David\n"
        "- [ ] [concepto] Entropía\n"
        f"- [x] [obra] El capital — procesado: {hoy} · borrador: _meta/queue_drafts/el-capital.md\n"
        f"- [x] [autor] Murray — estado: ya_existe · procesado: {hoy}\n"
        "- [ ] [concepto] Foo — estado: error · detalle: x\n",
    )

    r = runner.invoke(app, ["queue", "clear", "--all"], input="y\n")

    assert r.exit_code == 0
    assert "Se eliminarán 6 ítems de la cola, incluidos 3 pendientes. ¿Continuar? (y/N)" in r.output
    assert "✓ 6 ítem(s) eliminados" in r.output
    assert (proyecto / ARCHIVO_COLA).read_text(encoding="utf-8") == "# Cola\n"


def test_clear_all_tty_declinado_no_escribe(runner, proyecto, monkeypatch):
    _init(runner)
    _simular_tty(monkeypatch)
    contenido = "# Cola\n\n- [ ] [autor] Ada\n"
    _escribir_cola(proyecto, contenido)

    r = runner.invoke(app, ["queue", "clear", "--all"], input="n\n")

    assert r.exit_code == 0
    assert "Cancelado. No se modificó la cola." in r.output
    assert (proyecto / ARCHIVO_COLA).read_text(encoding="utf-8") == contenido


def test_clear_all_sin_tty_sin_yes_exit_2(runner, proyecto):
    _init(runner)
    contenido = "- [ ] [autor] Ada\n"
    _escribir_cola(proyecto, contenido)

    r = runner.invoke(app, ["queue", "clear", "--all"])

    assert r.exit_code == 2
    assert "Error:" in r.output
    assert "--yes" in r.output
    assert (proyecto / ARCHIVO_COLA).read_text(encoding="utf-8") == contenido


def test_clear_all_con_yes_sin_tty(runner, proyecto):
    _init(runner)
    _escribir_cola(proyecto, "- [ ] [autor] Ada\n- [x] [autor] David — procesado: 2026-12-29 · borrador: _meta/queue_drafts/david.md\n")

    r = runner.invoke(app, ["queue", "clear", "--all", "--yes"])

    assert r.exit_code == 0
    assert "✓ 2 ítem(s) eliminados" in r.output
    assert (proyecto / ARCHIVO_COLA).read_text(encoding="utf-8") == ""


def test_clear_all_sin_pendientes_no_pide_confirmacion(runner, proyecto):
    _init(runner)
    _escribir_cola(
        proyecto,
        "# Cola\n"
        "- [x] [autor] Ada — procesado: 2026-12-29 · borrador: _meta/queue_drafts/ada.md\n",
    )

    r = runner.invoke(app, ["queue", "clear", "--all"])

    assert r.exit_code == 0
    assert "✓ 1 ítem(s) eliminados" in r.output
    assert (proyecto / ARCHIVO_COLA).read_text(encoding="utf-8") == "# Cola\n"


def test_clear_nada_que_eliminar_amarillo_exit_0(runner, proyecto):
    _init(runner)
    contenido = "- [ ] [autor] Ada\n"
    _escribir_cola(proyecto, contenido)

    r = runner.invoke(app, ["queue", "clear", "--errors"])

    assert r.exit_code == 0
    assert "No hay items que eliminar." in r.output
    assert (proyecto / ARCHIVO_COLA).read_text(encoding="utf-8") == contenido


@pytest.mark.parametrize(
    "args",
    [
        ["queue", "remove", "1"],
        ["queue", "clear", "--processed"],
    ],
)
def test_remove_clear_linea_malformada_exit_2(runner, proyecto, args):
    _init(runner)
    _escribir_cola(proyecto, "- [ ] [autor] Ada\nesto no es válido\n")

    r = runner.invoke(app, args)

    assert r.exit_code == 2
    assert "Error:" in r.output
    assert "Línea 2" in r.output


@pytest.mark.parametrize("args", [["queue", "remove", "1"], ["queue", "clear", "--all", "--yes"]])
def test_remove_clear_proyecto_no_inicializado_exit_2(runner, proyecto, args):
    r = runner.invoke(app, args)

    assert r.exit_code == 2
    assert "Error:" in r.output
    assert "oc init" in r.output


# --- queue retype (add-queue-retype) ---


def test_retype_exito_mensaje_exacto(runner, proyecto):
    _init(runner)
    (proyecto / "_meta/queue.md").write_text("- [ ] [autor] Murray Rothbard — contexto: a\n", encoding="utf-8")
    r = runner.invoke(app, ["queue", "retype", "1", "--tipo", "concepto"])
    assert r.exit_code == 0, r.output
    assert "✓ Cambiado tipo: [autor] Murray Rothbard → [concepto] Murray Rothbard" in r.output
    assert (proyecto / "_meta/queue.md").read_text(encoding="utf-8") == "- [ ] [concepto] Murray Rothbard — contexto: a\n"


def test_retype_indice_fuera_de_rango(runner, proyecto):
    _init(runner)
    (proyecto / "_meta/queue.md").write_text("- [ ] [autor] Ada\n", encoding="utf-8")
    r = runner.invoke(app, ["queue", "retype", "99", "--tipo", "obra"])
    assert r.exit_code == 2
    assert "Error:" in r.output
    assert "fuera de rango" in r.output


def test_retype_indice_no_entero(runner, proyecto):
    _init(runner)
    (proyecto / "_meta/queue.md").write_text("- [ ] [autor] Ada\n", encoding="utf-8")
    r = runner.invoke(app, ["queue", "retype", "abc", "--tipo", "obra"])
    assert r.exit_code == 2
    assert "Índice inválido" in r.output


def test_retype_tipo_invalido(runner, proyecto):
    _init(runner)
    (proyecto / "_meta/queue.md").write_text("- [ ] [autor] Ada\n", encoding="utf-8")
    r = runner.invoke(app, ["queue", "retype", "1", "--tipo", "revista"])
    assert r.exit_code == 2
    assert "autor, obra, concepto" in r.output


def test_retype_mismo_tipo_amarillo_no_escribe(runner, proyecto):
    _init(runner)
    contenido = "- [ ] [autor] Ada\n"
    (proyecto / "_meta/queue.md").write_text(contenido, encoding="utf-8")
    r = runner.invoke(app, ["queue", "retype", "1", "--tipo", "autor"])
    assert r.exit_code == 0
    assert "ya es de tipo" in r.output
    assert (proyecto / "_meta/queue.md").read_text(encoding="utf-8") == contenido


def test_retype_procesado_avisa(runner, proyecto):
    _init(runner)
    (proyecto / "_meta/queue.md").write_text("- [x] [autor] Ada — procesado: 2026-01-01 · borrador: _meta/queue_drafts/ada.md\n", encoding="utf-8")
    r = runner.invoke(app, ["queue", "retype", "1", "--tipo", "concepto"])
    assert r.exit_code == 0, r.output
    assert "borrador existente no se regenera" in r.output
    texto = (proyecto / "_meta/queue.md").read_text(encoding="utf-8")
    assert "[concepto] Ada" in texto
    assert "borrador: _meta/queue_drafts/ada.md" in texto


def test_retype_obra_a_autor_avisa_y_parsea(runner, proyecto):
    _init(runner)
    (proyecto / "_meta/queue.md").write_text("- [ ] [obra] Ética — autor: Murray Rothbard · contexto: x\n", encoding="utf-8")
    r = runner.invoke(app, ["queue", "retype", "1", "--tipo", "autor"])
    assert r.exit_code == 0, r.output
    assert "se eliminó la meta 'autor: Murray Rothbard'" in r.output
    r2 = runner.invoke(app, ["queue", "list"])
    assert r2.exit_code == 0, r2.output
    assert "Ética" in r2.output


def test_retype_necesita_clarificacion_avisa_estado(runner, proyecto):
    _init(runner)
    (proyecto / "_meta/queue.md").write_text(
        "- [ ] [concepto] Huerta de Soto — estado: necesita_clarificación · candidatos: A, B\n", encoding="utf-8"
    )
    r = runner.invoke(app, ["queue", "retype", "1", "--tipo", "autor"])
    assert r.exit_code == 0, r.output
    assert "El ítem conserva estado 'necesita_clarificación' del tipo anterior" in r.output
    assert "no lo re-evaluará" in r.output


def test_retype_duplicado_activo_no_escribe(runner, proyecto):
    _init(runner)
    contenido = (
        "- [ ] [autor] Murray Rothbard\n"
        "- [ ] [concepto] Murray Rothbard\n"
    )
    (proyecto / "_meta/queue.md").write_text(contenido, encoding="utf-8")
    r = runner.invoke(app, ["queue", "retype", "1", "--tipo", "concepto"])
    assert r.exit_code == 0, r.output
    assert "ya existe en la cola" in r.output
    assert (proyecto / "_meta/queue.md").read_text(encoding="utf-8") == contenido


def test_retype_proyecto_no_inicializado(runner, proyecto):
    r = runner.invoke(app, ["queue", "retype", "1", "--tipo", "autor"])
    assert r.exit_code == 2
    assert "oc init" in r.output


def test_retype_sin_config_funciona(runner, proyecto):
    _init(runner)
    # asegurar que no hay config.yaml
    cfg = proyecto / "config.yaml"
    if cfg.exists():
        cfg.unlink()
    (proyecto / "_meta/queue.md").write_text("- [ ] [autor] Ada\n", encoding="utf-8")
    r = runner.invoke(app, ["queue", "retype", "1", "--tipo", "concepto"])
    assert r.exit_code == 0, r.output


def test_retype_malformada_exit_2(runner, proyecto):
    _init(runner)
    (proyecto / "_meta/queue.md").write_text("- [ ] rota sin tipo\n", encoding="utf-8")
    r = runner.invoke(app, ["queue", "retype", "1", "--tipo", "autor"])
    assert r.exit_code == 2
    assert "Error:" in r.output


def test_retype_integra_con_queue_list(runner, proyecto):
    _init(runner)
    (proyecto / "_meta/queue.md").write_text("- [ ] [autor] Ada Lovelace\n", encoding="utf-8")
    r = runner.invoke(app, ["queue", "retype", "1", "--tipo", "concepto"])
    assert r.exit_code == 0, r.output
    r2 = runner.invoke(app, ["queue", "list"])
    assert r2.exit_code == 0
    assert "concepto" in r2.output
    assert "Ada Lovelace" in r2.output
