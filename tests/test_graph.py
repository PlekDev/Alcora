from typing import Any

from langchain_core.messages import HumanMessage
from langchain_core.runnables import RunnableConfig
from langgraph.types import Command

from alcora.demo import CONSUMIDOR, FUERA_DE_ALCANCE, RENTA, DemoCase
from alcora.graph import compile_graph
from alcora.graph.builder import Node
from alcora.graph.stubs import STUB_NODES
from alcora.models.schemas import AgentName, AlcoraState, Review, ReviewIssue


def _start(case: DemoCase) -> AlcoraState:
    return {"case_id": case.id, "messages": [HumanMessage(content=m) for m in case.messages]}


def _cfg(thread: str) -> RunnableConfig:
    return {"configurable": {"thread_id": thread}}


def _graph(**overrides: Node) -> Any:
    """Grafo con nodos falsos: estas pruebas revisan la mecánica, no a los agentes."""
    nodes: dict[AgentName, Node] = {**STUB_NODES, **overrides}  # type: ignore[dict-item]
    return compile_graph(nodes=nodes)


def _agents(values: dict[str, Any]) -> list[str]:
    return [t.agent for t in values["trace"]]


def test_renta_de_punta_a_punta() -> None:
    g = _graph()
    g.invoke(_start(RENTA), _cfg("r"))
    assert g.get_state(_cfg("r")).next == ("aprobacion",)

    g.invoke(Command(resume={"approved": True}), _cfg("r"))
    values = g.get_state(_cfg("r")).values
    assert values["case_type"] == "renta"
    assert [d.name for d in values["deliverables"]] == [
        "carta_requerimiento",
        "cronologia",
        "mensaje_corto",
    ]
    assert {"analista_evidencia", "investigador_legal"} <= set(_agents(values))


def test_consumidor_genera_queja_profeco() -> None:
    g = _graph()
    g.invoke(_start(CONSUMIDOR), _cfg("c"))
    g.invoke(Command(resume={"approved": True}), _cfg("c"))
    names = [d.name for d in g.get_state(_cfg("c")).values["deliverables"]]
    assert "queja_profeco" in names


def test_fuera_de_alcance_deriva_y_termina() -> None:
    g = _graph()
    out = g.invoke(_start(FUERA_DE_ALCANCE), _cfg("f"))
    assert out["case_type"] == "fuera_de_alcance"
    assert out["referral"]
    assert "estratega" not in _agents(out)
    assert g.get_state(_cfg("f")).next == ()


def test_faltan_datos_espera_al_usuario() -> None:
    def interviewer(state: AlcoraState) -> dict[str, Any]:
        return {"missing_info": ["monto del depósito"]}

    g = _graph(entrevistador=interviewer)
    primer_turno: AlcoraState = {"case_id": "m", "messages": [HumanMessage(RENTA.messages[0])]}
    out = g.invoke(primer_turno, _cfg("m"))
    assert _agents(out) == ["entrevistador"]


def test_tras_tres_turnos_sigue_aunque_falten_datos() -> None:
    def interviewer(state: AlcoraState) -> dict[str, Any]:
        return {"missing_info": ["monto del depósito"]}

    g = _graph(entrevistador=interviewer)
    for i, texto in enumerate(["Mi casero no me regresa el depósito", "No sé", "No recuerdo"]):
        out = g.invoke({"case_id": "t", "messages": [HumanMessage(content=texto)]}, _cfg("t"))
        if i < 2:
            assert g.get_state(_cfg("t")).next == ()
    assert g.get_state(_cfg("t")).next == ("aprobacion",)
    assert out["case_type"] == "renta"
    ultimo = out["messages"][-1].content
    assert "ya puedo preparar una ruta" in ultimo
    assert "monto del depósito" in ultimo


def test_rechazo_de_estrategia_vuelve_al_estratega() -> None:
    g = _graph()
    g.invoke(_start(RENTA), _cfg("x"))
    g.invoke(
        Command(resume={"approved": False, "comments": "Reclama también intereses"}), _cfg("x")
    )
    state = g.get_state(_cfg("x"))
    assert state.next == ("aprobacion",)
    assert _agents(state.values).count("estratega") == 2


def test_revisor_rechaza_maximo_dos_vueltas() -> None:
    def reviewer(state: AlcoraState) -> dict[str, Any]:
        issue = ReviewIssue(draft_name="carta", severity="error", message="Cita inventada")
        return {"review": Review(approved=False, issues=[issue])}

    g = _graph(revisor=reviewer)
    g.invoke(_start(RENTA), _cfg("v"))
    out = g.invoke(Command(resume={"approved": True}), _cfg("v"))
    agents = _agents(out)
    assert agents.count("revisor") == 2
    assert agents.count("redactor") == 2
    assert agents[-1] == "entrega"


def test_agente_que_falla_usa_su_respaldo() -> None:
    def strategist(state: AlcoraState) -> dict[str, Any]:
        raise RuntimeError("se cayó el LLM")

    g = _graph(estratega=strategist)
    g.invoke(_start(RENTA), _cfg("b"))
    state = g.get_state(_cfg("b"))
    assert state.next == ("aprobacion",)
    assert state.values["strategy"].deliverables
    entry = next(t for t in state.values["trace"] if t.agent == "estratega")
    assert entry.message == "Se usó la versión de respaldo"
