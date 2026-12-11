"""Integración del grafo con los agentes reales de Persona 2 (sin LLM real)."""

from typing import Any

from langchain_core.language_models import FakeListChatModel
from langchain_core.messages import HumanMessage
from langchain_core.runnables import RunnableConfig
from langgraph.types import Command

from alcora.graph import compile_graph
from alcora.llm import set_chat_model

RENTA_COMPLETA = {
    "case_hint": "renta",
    "summary": "El arrendador no devuelve el depósito en garantía.",
    "state": "Jalisco",
    "city": "Guadalajara",
    "counterparty": "Arrendador Ficticio",
    "amount_mxn": "12000",
    "start_date": "2025-01-01",
    "end_date": "2026-10-01",
    "follow_up_question": "",
}


def _cfg(thread: str) -> RunnableConfig:
    return {"configurable": {"thread_id": thread}}


def _say(g: Any, thread: str, text: str) -> dict[str, Any]:
    out: dict[str, Any] = g.invoke(
        {"case_id": thread, "messages": [HumanMessage(content=text)]}, _cfg(thread)
    )
    return out


def _agents(values: dict[str, Any]) -> list[str]:
    return [t.agent for t in values["trace"]]


def test_renta_con_llm_falso_llega_a_la_entrega() -> None:
    import json

    # 1.ª respuesta: el entrevistador extrae todo. El resto no es JSON válido, así que
    # investigador, estratega y revisor usan su ruta en Python.
    set_chat_model(FakeListChatModel(responses=[json.dumps(RENTA_COMPLETA)] + ["x"] * 20))
    g = compile_graph()
    _say(g, "r", "Me salí del depa en Guadalajara y el arrendador no me regresa $12,000")
    state = g.get_state(_cfg("r"))
    assert state.next == ("aprobacion",)
    values = state.values
    assert values["case_type"] == "renta"
    assert values["case_facts"].amount_mxn == 12000
    assert all(c.citation_id.startswith("ccjal-") for c in values["legal_basis"])
    assert values["strategy"].amount_claimed_mxn == 12000

    g.invoke(Command(resume={"approved": True}), _cfg("r"))
    values = g.get_state(_cfg("r")).values
    assert values["deliverables"]
    # El redactor falso no cita evidencia: el revisor real lo rechaza y se agota el límite.
    assert _agents(values).count("revisor") == 2


def test_sin_llm_la_entrevista_no_se_atora() -> None:
    set_chat_model(None)
    g = compile_graph()
    _say(g, "s", "El arrendador no me regresa el depósito de mi depa en Guadalajara")
    assert g.get_state(_cfg("s")).next == ()  # pide datos
    _say(g, "s", "Eran 12000 pesos")
    _say(g, "s", "Me salí en octubre")
    state = g.get_state(_cfg("s"))
    assert state.next == ("aprobacion",)
    assert state.values["legal_basis"]
    assert state.values["strategy"].steps


def test_fuera_de_alcance_con_agentes_reales() -> None:
    set_chat_model(None)
    g = compile_graph()
    out = _say(g, "f", "Mi patrón me despidió sin pagarme el finiquito")
    assert out["case_type"] == "fuera_de_alcance"
    assert out["referral"]
    assert "estratega" not in _agents(out)
