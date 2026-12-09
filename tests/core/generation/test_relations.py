"""Tests for ``core.generation.relations``.

Spec: openspec/changes/add-analyze-relations/specs/core-generation/spec.md
"""

import json
from pathlib import Path

import pytest

from core.generation.relations import (
    RelacionPropuesta,
    analizar_relaciones,
    prompt_relaciones,
)
from core.ingestion.assembler import ensamblar_documento
from core.query import ParCandidato, añadir_relacion
from schemas.documento import DocumentoMetadata
from schemas.relacion import TIPOS_RELACION


class FakeLLM:
    """Always answers with the same text, recording the prompts."""

    def __init__(self, respuesta: str):
        self.respuesta = respuesta
        self.prompts: list[str] = []

    def generar(self, prompt: str) -> str:
        self.prompts.append(prompt)
        return self.respuesta


class SecuenciaLLM:
    """Returns a different answer per call."""

    def __init__(self, respuestas: list[str]):
        self.respuestas = list(respuestas)
        self.prompts: list[str] = []

    def generar(self, prompt: str) -> str:
        self.prompts.append(prompt)
        return self.respuestas[len(self.prompts) - 1]


def _escribir_doc(
    directorio: Path,
    titulo: str,
    cuerpo: str = "Cuerpo del documento.",
    resumen: str | None = "Resumen.",
    doc_id: str | None = None,
) -> Path:
    propuestos: dict = {"titulo": titulo, "tags": [], "conceptos": []}
    if resumen is not None:
        propuestos["resumen"] = resumen
    doc = ensamblar_documento(
        cuerpo,
        propuestos,
        {"id": DocumentoMetadata.generar_id(titulo), "tipo": "pdf", "archivo_original": "origen.pdf"},
    )
    if doc_id is not None:
        doc.id = doc_id
    destino = directorio / f"{doc.id}.md"
    destino.write_text(doc.to_markdown(cuerpo), encoding="utf-8")
    return destino


@pytest.fixture
def proyecto(tmp_path: Path) -> Path:
    (tmp_path / "00_inbox").mkdir()
    (tmp_path / "10_docs").mkdir()
    return tmp_path


def _tres_docs(proyecto: Path) -> None:
    _escribir_doc(proyecto / "00_inbox", "Alfa", doc_id="alfa")
    _escribir_doc(proyecto / "10_docs", "Beta", doc_id="beta")
    _escribir_doc(proyecto / "10_docs", "Gamma", doc_id="gamma")


def _propuesta(origen: str, destino: str, tipo: str = "apoya", confianza: float = 0.9) -> dict:
    return {
        "origen": origen,
        "destino": destino,
        "tipo": tipo,
        "justificacion": "Porque sí.",
        "confianza": confianza,
    }


def test_analizar_relaciones_devuelve_propuestas_ordenadas(proyecto: Path):
    _tres_docs(proyecto)
    llm = FakeLLM(
        json.dumps(
            [
                _propuesta("beta", "alfa", "apoya"),
                _propuesta("alfa", "beta", "refuta"),
            ]
        )
    )

    propuestas = analizar_relaciones(proyecto, llm)

    assert propuestas == [
        RelacionPropuesta("alfa", "beta", "refuta", "Porque sí.", 0.9),
        RelacionPropuesta("beta", "alfa", "apoya", "Porque sí.", 0.9),
    ]
    assert len(llm.prompts) == 1


def test_hace_una_sola_llamada_con_todos_los_documentos(proyecto: Path):
    _tres_docs(proyecto)
    llm = FakeLLM("[]")

    analizar_relaciones(proyecto, llm)

    assert len(llm.prompts) == 1
    prompt = llm.prompts[0]
    for doc_id in ("alfa", "beta", "gamma"):
        assert f"- {doc_id}:" in prompt


def test_descarta_confianza_bajo_el_umbral(proyecto: Path):
    _tres_docs(proyecto)
    llm = FakeLLM(
        json.dumps(
            [
                _propuesta("alfa", "beta", confianza=0.5),
                _propuesta("alfa", "gamma", "refuta", confianza=0.9),
            ]
        )
    )

    propuestas = analizar_relaciones(proyecto, llm, min_confianza=0.7)

    assert [p.destino for p in propuestas] == ["gamma"]


def test_descarta_confianza_no_numerica(proyecto: Path):
    _tres_docs(proyecto)
    invalida = _propuesta("alfa", "beta")
    invalida["confianza"] = "alta"
    llm = FakeLLM(
        json.dumps([invalida, _propuesta("alfa", "gamma", "refuta", confianza=0.9)])
    )

    propuestas = analizar_relaciones(proyecto, llm)

    assert [p.destino for p in propuestas] == ["gamma"]


def test_descarta_confianza_fuera_de_rango(proyecto: Path):
    _tres_docs(proyecto)
    llm = FakeLLM(json.dumps([_propuesta("alfa", "beta", confianza=1.5)]))

    assert analizar_relaciones(proyecto, llm) == []


def test_descarta_tipo_invalido(proyecto: Path):
    _tres_docs(proyecto)
    llm = FakeLLM(
        json.dumps(
            [
                _propuesta("alfa", "beta", "relacionado_con"),
                _propuesta("alfa", "gamma", "depende_de"),
            ]
        )
    )

    propuestas = analizar_relaciones(proyecto, llm)

    assert [p.tipo for p in propuestas] == ["depende_de"]


def test_descarta_documentos_inexistentes(proyecto: Path):
    _tres_docs(proyecto)
    llm = FakeLLM(
        json.dumps(
            [
                _propuesta("alfa", "fantasma"),
                _propuesta("fantasma", "beta"),
                _propuesta("alfa", "beta"),
            ]
        )
    )

    propuestas = analizar_relaciones(proyecto, llm)

    assert [(p.origen, p.destino) for p in propuestas] == [("alfa", "beta")]


def test_descarta_auto_relacion(proyecto: Path):
    _tres_docs(proyecto)
    llm = FakeLLM(json.dumps([_propuesta("alfa", "alfa")]))

    assert analizar_relaciones(proyecto, llm) == []


def test_descarta_relacion_ya_existente(proyecto: Path):
    _tres_docs(proyecto)
    añadir_relacion(proyecto, "alfa", "beta", "apoya")
    llm = FakeLLM(
        json.dumps(
            [
                _propuesta("alfa", "beta", "apoya"),
                _propuesta("alfa", "beta", "refuta"),
            ]
        )
    )

    propuestas = analizar_relaciones(proyecto, llm)

    assert [(p.destino, p.tipo) for p in propuestas] == [("beta", "refuta")]


def test_descarta_triple_repetida_en_la_misma_respuesta(proyecto: Path):
    _tres_docs(proyecto)
    llm = FakeLLM(
        json.dumps([_propuesta("alfa", "beta"), _propuesta("alfa", "beta")])
    )

    propuestas = analizar_relaciones(proyecto, llm)

    assert len(propuestas) == 1


def test_descarta_elementos_incompletos(proyecto: Path):
    _tres_docs(proyecto)
    llm = FakeLLM(
        json.dumps(
            [
                {"origen": "alfa"},
                "no soy un objeto",
                _propuesta("alfa", "beta"),
            ]
        )
    )

    propuestas = analizar_relaciones(proyecto, llm)

    assert len(propuestas) == 1


def test_respuesta_irrecuperable_lanza_valueerror(proyecto: Path):
    _tres_docs(proyecto)
    llm = FakeLLM("No encontré relaciones entre los documentos.")

    with pytest.raises(ValueError, match="JSON"):
        analizar_relaciones(proyecto, llm)


def test_recupera_json_entre_fences_y_wrapper(proyecto: Path):
    _tres_docs(proyecto)
    llm = FakeLLM(
        "Aquí están las relaciones:\n"
        "```json\n"
        + json.dumps({"relaciones": [_propuesta("alfa", "beta")]})
        + "\n```\n"
    )

    propuestas = analizar_relaciones(proyecto, llm)

    assert [(p.origen, p.destino) for p in propuestas] == [("alfa", "beta")]


def test_objeto_unico_se_envuelve_en_array(proyecto: Path):
    _tres_docs(proyecto)
    llm = FakeLLM(json.dumps(_propuesta("alfa", "beta")))

    propuestas = analizar_relaciones(proyecto, llm)

    assert [(p.origen, p.destino, p.tipo) for p in propuestas] == [
        ("alfa", "beta", "apoya")
    ]


def test_objeto_unico_con_origen_inexistente_se_descarta(proyecto: Path):
    _tres_docs(proyecto)
    llm = FakeLLM(json.dumps(_propuesta("sistema", "beta")))

    assert analizar_relaciones(proyecto, llm) == []


def test_respuesta_array_vacio_devuelve_vacio(proyecto: Path):
    _tres_docs(proyecto)
    llm = FakeLLM("[]")

    assert analizar_relaciones(proyecto, llm) == []


def test_proyecto_vacio_no_llama_al_llm(proyecto: Path):
    llm = FakeLLM("[]")

    assert analizar_relaciones(proyecto, llm) == []
    assert llm.prompts == []


def test_proyecto_inexistente_lanza_filenotfound(tmp_path: Path):
    llm = FakeLLM("[]")

    with pytest.raises(FileNotFoundError, match="oc init"):
        analizar_relaciones(tmp_path, llm)
    assert llm.prompts == []


@pytest.mark.parametrize("umbral", [-0.1, 1.5])
def test_min_confianza_invalido_falla_antes_del_llm(proyecto: Path, umbral: float):
    _tres_docs(proyecto)
    llm = FakeLLM("[]")

    with pytest.raises(ValueError, match="min_confianza"):
        analizar_relaciones(proyecto, llm, min_confianza=umbral)
    assert llm.prompts == []


def test_prompt_usa_el_resumen_del_frontmatter(proyecto: Path):
    _escribir_doc(
        proyecto / "00_inbox",
        "Alfa",
        cuerpo="Palabra del cuerpo que no debe salir.",
        resumen="Resumen de alfa.",
        doc_id="alfa",
    )
    llm = FakeLLM("[]")

    analizar_relaciones(proyecto, llm)

    assert "- alfa: Resumen de alfa." in llm.prompts[0]
    assert "Palabra del cuerpo" not in llm.prompts[0]


def test_prompt_cae_a_las_primeras_500_palabras(proyecto: Path):
    cuerpo = " ".join(f"w{i:03d}" for i in range(600))
    _escribir_doc(
        proyecto / "00_inbox", "Doc", cuerpo=cuerpo, resumen=None, doc_id="alfa"
    )
    llm = FakeLLM("[]")

    analizar_relaciones(proyecto, llm)

    # El cuerpo guardado empieza con "# Doc", así que las 500 primeras palabras
    # cubren la cabecera más w000..w497.
    assert "w000" in llm.prompts[0]
    assert "w497" in llm.prompts[0]
    assert "w498" not in llm.prompts[0]
    assert "w599" not in llm.prompts[0]


def test_prompt_lista_ids_tipos_ejemplo_y_prohibiciones():
    prompt = prompt_relaciones(
        [("alfa", "Resumen de alfa."), ("beta", "Resumen de beta.")]
    )

    assert "Documentos válidos" in prompt
    assert "alfa, beta" in prompt
    for tipo in TIPOS_RELACION:
        assert tipo in prompt
    assert '[{"origen": "alfa", "destino": "beta", "tipo": "apoya"' in prompt
    assert "No inventes documentos" in prompt
    assert "No inventes tipos" in prompt
    assert "devuelve []" in prompt
    for clave in ("origen", "destino", "tipo", "justificacion", "confianza"):
        assert clave in prompt


def _par(tipo: str = "apoya", confianza: float = 0.9) -> str:
    return json.dumps(
        {"tipo": tipo, "justificacion": "Porque sí.", "confianza": confianza}
    )


def test_analizar_relaciones_con_candidatos_hace_una_llamada_por_par(proyecto: Path):
    _tres_docs(proyecto)
    candidatos = [
        ParCandidato("alfa", "beta", {"autor_compartido": ["Ana"]}),
        ParCandidato("beta", "gamma", {"conceptos_compartidos": ["estado"]}),
    ]
    llm = SecuenciaLLM([_par(), _par("refuta")])

    propuestas = analizar_relaciones(proyecto, llm, candidatos=candidatos)

    assert len(llm.prompts) == 2
    assert [(p.origen, p.destino, p.tipo) for p in propuestas] == [
        ("alfa", "beta", "apoya"),
        ("beta", "gamma", "refuta"),
    ]


def test_prompt_candidato_incluye_documentos_y_senales(proyecto: Path):
    _tres_docs(proyecto)
    candidato = ParCandidato(
        "alfa",
        "beta",
        {
            "autor_compartido": ["Ludwig von Mises"],
            "cita_directa": "alfa cita a beta",
        },
    )
    llm = FakeLLM(_par())

    analizar_relaciones(proyecto, llm, candidatos=[candidato])

    prompt = llm.prompts[0]
    assert "Documento A (alfa):" in prompt
    assert "Documento B (beta):" in prompt
    assert "autor_compartido: Ludwig von Mises" in prompt
    assert "cita_directa: alfa cita a beta" in prompt
    assert "No inventes tipos" in prompt
    assert "Tipo: [" in prompt


def test_candidato_respuesta_sin_ids_usa_el_par(proyecto: Path):
    _tres_docs(proyecto)
    llm = FakeLLM(json.dumps({"tipo": "apoya", "justificacion": "X.", "confianza": 0.8}))

    propuestas = analizar_relaciones(
        proyecto, llm, candidatos=[ParCandidato("alfa", "beta", {"tags_compartidos": ["t"]})]
    )

    assert len(propuestas) == 1
    assert propuestas[0].origen == "alfa"
    assert propuestas[0].destino == "beta"


def test_candidato_respuesta_vacia_no_detiene(proyecto: Path):
    _tres_docs(proyecto)
    llm = SecuenciaLLM(["[]", _par()])

    propuestas = analizar_relaciones(
        proyecto,
        llm,
        candidatos=[
            ParCandidato("alfa", "beta", {"tags_compartidos": ["x"]}),
            ParCandidato("beta", "gamma", {"tags_compartidos": ["x"]}),
        ],
    )

    assert [(p.origen, p.destino) for p in propuestas] == [("beta", "gamma")]


def test_candidato_id_desconocido_falla_antes_del_llm(proyecto: Path):
    _escribir_doc(proyecto / "00_inbox", "Alfa", doc_id="alfa")
    llm = FakeLLM(_par())

    with pytest.raises(ValueError, match="fantasma"):
        analizar_relaciones(
            proyecto,
            llm,
            candidatos=[ParCandidato("alfa", "fantasma", {"tags_compartidos": ["x"]})],
        )

    assert llm.prompts == []


def test_candidato_progreso_reporta_cada_par(proyecto: Path):
    _tres_docs(proyecto)
    llm = SecuenciaLLM([_par(), _par()])
    pasos: list[tuple[int, int]] = []

    analizar_relaciones(
        proyecto,
        llm,
        candidatos=[
            ParCandidato("alfa", "beta", {"tags_compartidos": ["x"]}),
            ParCandidato("beta", "gamma", {"tags_compartidos": ["x"]}),
        ],
        progreso=lambda i, n: pasos.append((i, n)),
    )

    assert pasos == [(1, 2), (2, 2)]


def test_candidatos_vacios_no_llama_al_llm(proyecto: Path):
    _tres_docs(proyecto)
    llm = FakeLLM(_par())

    assert analizar_relaciones(proyecto, llm, candidatos=[]) == []
    assert llm.prompts == []


def test_candidato_respeta_umbral(proyecto: Path):
    _tres_docs(proyecto)
    llm = FakeLLM(_par(confianza=0.4))

    propuestas = analizar_relaciones(
        proyecto,
        llm,
        min_confianza=0.7,
        candidatos=[ParCandidato("alfa", "beta", {"tags_compartidos": ["x"]})],
    )

    assert propuestas == []


def test_candidato_respuesta_irrecuperable_lanza_valueerror(proyecto: Path):
    _tres_docs(proyecto)
    llm = FakeLLM("esto no es JSON")

    with pytest.raises(ValueError):
        analizar_relaciones(
            proyecto,
            llm,
            candidatos=[ParCandidato("alfa", "beta", {"tags_compartidos": ["x"]})],
        )


def test_candidato_descarta_tipo_invalido_y_relacion_existente(proyecto: Path):
    _tres_docs(proyecto)
    añadir_relacion(proyecto, "beta", "gamma", "cita")
    llm = SecuenciaLLM([_par("relacionado_con"), _par("cita")])

    propuestas = analizar_relaciones(
        proyecto,
        llm,
        candidatos=[
            ParCandidato("alfa", "beta", {"tags_compartidos": ["x"]}),
            ParCandidato("beta", "gamma", {"tags_compartidos": ["x"]}),
        ],
    )

    assert propuestas == []


def test_candidato_justificacion_usa_titulos_reales(proyecto: Path):
    _tres_docs(proyecto)
    llm = FakeLLM(
        json.dumps(
            {
                "tipo": "apoya",
                "justificacion": "Documento A apoya a Documento B porque comparten tesis.",
                "confianza": 0.9,
            }
        )
    )

    propuestas = analizar_relaciones(
        proyecto,
        llm,
        candidatos=[ParCandidato("alfa", "beta", {"autor_compartido": ["Ana"]})],
    )

    assert len(propuestas) == 1
    assert propuestas[0].justificacion == "Alfa apoya a Beta porque comparten tesis."
    assert "Documento A" not in propuestas[0].justificacion
    assert "Documento B" not in propuestas[0].justificacion


def test_modo_sin_candidatos_no_reescribe_justificacion(proyecto: Path):
    _tres_docs(proyecto)
    llm = FakeLLM(
        json.dumps(
            [
                {
                    "origen": "alfa",
                    "destino": "beta",
                    "tipo": "apoya",
                    "justificacion": "Documento A apoya a Documento B.",
                    "confianza": 0.9,
                }
            ]
        )
    )

    propuestas = analizar_relaciones(proyecto, llm)

    assert len(propuestas) == 1
    assert propuestas[0].justificacion == "Documento A apoya a Documento B."


def test_reescritura_es_case_sensitive(proyecto: Path):
    _tres_docs(proyecto)
    llm = FakeLLM(
        json.dumps(
            {
                "tipo": "apoya",
                "justificacion": "documento a y documento b no se sustituyen.",
                "confianza": 0.9,
            }
        )
    )

    propuestas = analizar_relaciones(
        proyecto,
        llm,
        candidatos=[ParCandidato("alfa", "beta", {"tags_compartidos": ["x"]})],
    )

    assert len(propuestas) == 1
    assert propuestas[0].justificacion == "documento a y documento b no se sustituyen."
