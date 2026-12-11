"""Construcción del grafo de Alcora."""

from __future__ import annotations

import sqlite3
import time
from pathlib import Path
from typing import Any, Protocol

from langchain_core.messages import AIMessage
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.config import get_stream_writer
from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph
from langgraph.types import interrupt
from pydantic import BaseModel

from alcora.agents.classifier import classifier
from alcora.graph import routing, stubs
from alcora.models import schemas
from alcora.models.schemas import (
    AgentEvent,
    AgentName,
    AlcoraState,
    TraceEntry,
    UserApproval,
)


class Node(Protocol):
    def __call__(self, state: AlcoraState) -> dict[str, Any]: ...


def referral(state: AlcoraState) -> dict[str, Any]:
    return {"messages": [AIMessage(content=state.get("referral", ""))]}


def approval(state: AlcoraState) -> dict[str, Any]:
    """Pausa el grafo y espera la decisión del usuario sobre la estrategia.

    Se reanuda con `Command(resume={"approved": bool, "comments": str})`.
    """
    strategy = state.get("strategy")
    answer = interrupt(
        {
            "tipo": "aprobacion_estrategia",
            "estrategia": strategy.model_dump(mode="json") if strategy else None,
        }
    )
    return {"user_approval": UserApproval.model_validate(answer)}


# Cambia aquí cada nodo falso por el real cuando su dueño lo termine.
NODES: dict[AgentName, Node] = {
    "entrevistador": stubs.interviewer,
    "clasificador": classifier,
    "derivacion": referral,
    "analista_evidencia": stubs.evidence,
    "investigador_legal": stubs.legal_researcher,
    "estratega": stubs.strategist,
    "aprobacion": approval,
    "redactor": stubs.drafter,
    "revisor": stubs.reviewer,
    "entrega": stubs.delivery,
}


def _emit(event: AgentEvent) -> None:
    get_stream_writer()(event.model_dump())


def instrument(name: AgentName, fn: Node) -> Node:
    """Envuelve un nodo: emite eventos SSE y agrega su tiempo a `trace`."""

    def wrapped(state: AlcoraState) -> dict[str, Any]:
        _emit(AgentEvent(agente=name, estado="en_curso"))
        start = time.perf_counter()
        try:
            update = fn(state)
        except Exception as exc:
            if type(exc).__name__ == "GraphInterrupt":
                raise
            ms = int((time.perf_counter() - start) * 1000)
            _emit(AgentEvent(agente=name, estado="error", mensaje=str(exc)[:200], ms=ms))
            raise
        ms = int((time.perf_counter() - start) * 1000)
        _emit(AgentEvent(agente=name, estado="listo", ms=ms))
        return {**update, "trace": [TraceEntry(agent=name, status="listo", ms=ms)]}

    wrapped.__name__ = name
    return wrapped


def build_graph(nodes: dict[AgentName, Node] | None = None) -> StateGraph[AlcoraState]:
    n = {**NODES, **(nodes or {})}
    g: StateGraph[AlcoraState] = StateGraph(AlcoraState)
    for name, fn in n.items():
        g.add_node(name, instrument(name, fn))

    g.add_edge(START, "entrevistador")
    g.add_conditional_edges("entrevistador", routing.after_interviewer, ["clasificador", END])
    g.add_conditional_edges(
        "clasificador",
        routing.after_classifier,
        ["derivacion", "analista_evidencia", "investigador_legal"],
    )
    g.add_edge("derivacion", END)
    g.add_edge(["analista_evidencia", "investigador_legal"], "estratega")
    g.add_edge("estratega", "aprobacion")
    g.add_conditional_edges("aprobacion", routing.after_approval, ["redactor", "estratega"])
    g.add_edge("redactor", "revisor")
    g.add_conditional_edges("revisor", routing.after_reviewer, ["entrega", "redactor"])
    g.add_edge("entrega", END)
    return g


def serializer() -> JsonPlusSerializer:
    """Serializador que permite restaurar los modelos de `schemas.py` del checkpoint."""
    allowed = [
        ("alcora.models.schemas", name)
        for name, obj in vars(schemas).items()
        if isinstance(obj, type)
        and issubclass(obj, BaseModel)
        and obj.__module__ == schemas.__name__
    ]
    return JsonPlusSerializer(allowed_msgpack_modules=allowed)


def sqlite_checkpointer(path: Path) -> SqliteSaver:
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, check_same_thread=False)
    return SqliteSaver(conn, serde=serializer())


def compile_graph(
    checkpointer: BaseCheckpointSaver[Any] | None = None,
    nodes: dict[AgentName, Node] | None = None,
) -> CompiledStateGraph[AlcoraState]:
    return build_graph(nodes).compile(
        checkpointer=checkpointer or InMemorySaver(serde=serializer())
    )
