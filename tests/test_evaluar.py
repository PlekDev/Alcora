from langchain_core.messages import HumanMessage
from langgraph.types import Command

from alcora.agents.legal_researcher import legal_researcher
from alcora.agents.reviewer import reviewer
from alcora.agents.strategist import strategist
from alcora.demo import CONSUMIDOR
from alcora.evaluar import format_report, run_evaluation
from alcora.graph import compile_graph, stubs


def test_bateria_de_evaluacion_completa() -> None:
    report = run_evaluation(offline=True)
    assert report.total >= 10
    assert report.classifier_hits == report.total
    assert report.citations_hits == report.total
    assert report.strategy_hits == report.total
    assert report.reviewer_hits == report.total
    text = format_report(report)
    assert f"Clasificador: {report.total}/{report.total}" in text


def test_integracion_parcial_en_grafo_con_nodos_reales_p2() -> None:
    graph = compile_graph(
        nodes={
            # Entrevistador y redactor falsos para probar el rechazo en 2 vueltas del revisor.
            "entrevistador": stubs.interviewer,
            "investigador_legal": legal_researcher,
            "estratega": strategist,
            "redactor": stubs.drafter,
            "revisor": reviewer,
        }
    )
    cfg = {"configurable": {"thread_id": "p2-integracion"}}
    graph.invoke(
        {"case_id": "p2-integracion", "messages": [HumanMessage(content=CONSUMIDOR.messages[0])]},
        cfg,  # type: ignore[arg-type]
    )
    assert graph.get_state(cfg).next == ("aprobacion",)  # type: ignore[arg-type]
    graph.invoke(Command(resume={"approved": True}), cfg)  # type: ignore[arg-type]
    values = graph.get_state(cfg).values  # type: ignore[arg-type]
    assert values["legal_basis"]
    assert values["strategy"].deliverables == ["reclamo_proveedor", "queja_profeco", "cronologia"]
    # stubs.drafter genera "(borrador)", por lo que el revisor real lo rechaza 2 veces
    revisor_runs = sum(1 for t in values["trace"] if t.agent == "revisor")
    assert revisor_runs == 2
