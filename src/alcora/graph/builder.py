"""Construcción del grafo de Alcora."""

from __future__ import annotations

import logging
import sqlite3
import time
from pathlib import Path
from typing import Any

from langchain_core.messages import AIMessage
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.config import get_stream_writer
from langgraph.errors import GraphBubbleUp
from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph
from langgraph.types import interrupt
from pydantic import BaseModel

from alcora.agents.classifier import classifier
from alcora.agents.interviewer import interviewer
from alcora.agents.legal_researcher import legal_researcher
from alcora.agents.reviewer import reviewer
from alcora.agents.strategist import strategist
from alcora.config import get_settings
from alcora.graph import adapters, routing, stubs
from alcora.models import schemas
from alcora.models.schemas import (
    AgentEvent,
    AgentName,
    AlcoraState,
    TraceEntry,
    UserApproval,
)

log = logging.getLogger(__name__)


Node = stubs.Node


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
    "entrevistador": interviewer,  # Persona 2
    "clasificador": classifier,
    "derivacion": referral,
    "analista_evidencia": adapters.evidence_node,  # Persona 3
    "investigador_legal": legal_researcher,  # Persona 2
    "estratega": strategist,  # Persona 2
    "aprobacion": approval,
    "redactor": adapters.drafter_node,  # Persona 3
    "revisor": reviewer,  # Persona 2
    "entrega": adapters.delivery_node,  # Persona 3
}


def _emit(event: AgentEvent) -> None:
    get_stream_writer()(event.model_dump())


def no_evidence(state: AlcoraState) -> dict[str, Any]:
    """Respaldo del analista: mejor sin hechos que con hechos inventados."""
    return {"evidence": [], "timeline": []}


# Respaldo de cada agente: si el nodo real falla, se usa este para que el caso no se caiga.
FALLBACKS: dict[AgentName, Node] = {
    "entrevistador": stubs.interviewer,
    "analista_evidencia": no_evidence,
    "investigador_legal": stubs.legal_researcher,
    "estratega": stubs.strategist,
    "redactor": stubs.drafter,
    "revisor": stubs.reviewer,
    "entrega": stubs.delivery,
}

FALLBACK_MESSAGE = "Se usó la versión de respaldo"


def instrument(name: AgentName, fn: Node, fallback: Node | None = None) -> Node:
    """Envuelve un nodo: emite eventos SSE, agrega su tiempo a `trace` y, si falla,
    usa `fallback` (cuando existe) en lugar de tumbar el caso."""

    def wrapped(state: AlcoraState) -> dict[str, Any]:
        _emit(AgentEvent(agente=name, estado="en_curso"))
        start = time.perf_counter()
        message = ""
        try:
            update = fn(state)
        except GraphBubbleUp:  # interrupt() y similares: no son errores
            raise
        except Exception as exc:
            ms = int((time.perf_counter() - start) * 1000)
            if fallback is None or fallback is fn:
                _emit(AgentEvent(agente=name, estado="error", mensaje=str(exc)[:200], ms=ms))
                raise
            log.exception("El agente %s falló; se usa su respaldo", name)
            update = fallback(state)
            message = FALLBACK_MESSAGE
        ms = int((time.perf_counter() - start) * 1000)
        _emit(AgentEvent(agente=name, estado="listo", mensaje=message, ms=ms))
        entry = TraceEntry(agent=name, status="listo", ms=ms, message=message)
        return {**update, "trace": [entry]}

    wrapped.__name__ = name
    return wrapped


def interview_limit(fn: Node) -> Node:
    """Si se llegó al límite de turnos, cambia la pregunta del entrevistador por un aviso.

    Sin esto, el chat terminaría con "necesito unos datos más" mientras el grafo ya avanzó.
    """

    def wrapped(state: AlcoraState) -> dict[str, Any]:
        update = fn(state)
        missing: list[str] = update.get("missing_info") or []
        limit = get_settings().max_interview_turns
        if missing and routing.user_turns(state) >= limit:
            update = {**update, "messages": [AIMessage(content=limit_message(missing))]}
        return update

    return wrapped


def limit_message(missing: list[str]) -> str:
    pending = "\n".join(f"- {item}" for item in missing)
    return (
        "Gracias. Con lo que me contaste ya puedo preparar una ruta para tu caso.\n"
        "Estos datos quedarán marcados en los documentos para que los completes:\n"
        f"{pending}"
    )


def build_graph(nodes: dict[AgentName, Node] | None = None) -> StateGraph[AlcoraState]:
    n = {**NODES, **(nodes or {})}
    n["entrevistador"] = interview_limit(n["entrevistador"])
    g: StateGraph[AlcoraState] = StateGraph(AlcoraState)
    for name, fn in n.items():
        g.add_node(name, instrument(name, fn, FALLBACKS.get(name)))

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
