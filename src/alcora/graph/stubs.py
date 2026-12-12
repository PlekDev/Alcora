"""Nodos falsos que pasan el estado de punta a punta.

Se usan mientras cada dueño termina su agente. Cuando un agente real esté listo,
Persona 1 cambia la referencia en `graph/builder.py::NODES`.
"""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal
from typing import Any, Protocol

from langchain_core.messages import AIMessage

from alcora.models.schemas import (
    AgentName,
    AlcoraState,
    CaseFacts,
    Deadline,
    Deliverable,
    Draft,
    DraftKind,
    Evidence,
    LegalCitation,
    Review,
    Strategy,
    TimelineEvent,
)


class Node(Protocol):
    def __call__(self, state: AlcoraState) -> dict[str, Any]: ...


DELIVERABLES: dict[str, list[DraftKind]] = {
    "renta": ["carta_requerimiento", "cronologia", "mensaje_corto"],
    "consumidor": ["reclamo_proveedor", "queja_profeco", "cronologia"],
    "servicios": ["requerimiento_pago", "cronologia", "mensaje_corto"],
}


def interviewer(state: AlcoraState) -> dict[str, Any]:
    texts = [
        m.content
        for m in state.get("messages", [])
        if m.type == "human" and isinstance(m.content, str)
    ]
    return {
        "case_facts": CaseFacts(summary=" ".join(texts)),
        "missing_info": [],
        "messages": [AIMessage(content="Gracias, ya tengo lo necesario. Voy a revisar tu caso.")],
    }


def evidence(state: AlcoraState) -> dict[str, Any]:
    items = [
        Evidence(id=f"ev-{i}", file_id=f.id, filename=f.filename, page=1, quote="(pendiente)")
        for i, f in enumerate(state.get("files", []), start=1)
    ]
    timeline = [
        TimelineEvent(
            date=date.today(),
            description="(cronología pendiente)",
            evidence_ids=[e.id for e in items],
        )
    ]
    return {"evidence": items, "timeline": timeline}


def legal_researcher(state: AlcoraState) -> dict[str, Any]:
    return {
        "legal_basis": [
            LegalCitation(
                citation_id="pendiente-1",
                law="TODO: verificar en fuente oficial",
                article="TODO",
                text="TODO: verificar en fuente oficial",
                source_url="",
                consulted_on=date.today(),
            )
        ]
    }


def strategist(state: AlcoraState) -> dict[str, Any]:
    facts = state.get("case_facts") or CaseFacts()
    kinds = DELIVERABLES.get(state.get("case_type", ""), [])
    return {
        "strategy": Strategy(
            summary="Estrategia provisional (nodo falso).",
            steps=["Enviar requerimiento por escrito", "Esperar respuesta"],
            amount_claimed_mxn=facts.amount_mxn or Decimal("0"),
            deadlines=[
                Deadline(
                    description="Plazo para responder el requerimiento",
                    due_date=date.today() + timedelta(days=10),
                )
            ],
            risks=["Estrategia generada por un nodo falso"],
            deliverables=kinds,
        )
    }


def drafter(state: AlcoraState) -> dict[str, Any]:
    strategy = state.get("strategy")
    kinds = strategy.deliverables if strategy else []
    return {
        "drafts": [
            Draft(name=k, kind=k, title=k.replace("_", " ").capitalize(), body="(borrador)")
            for k in kinds
        ]
    }


def reviewer(state: AlcoraState) -> dict[str, Any]:
    return {"review": Review(approved=True)}


def delivery(state: AlcoraState) -> dict[str, Any]:
    case_id = state.get("case_id", "caso")
    return {
        "deliverables": [
            Deliverable(
                name=d.name, filename=f"{d.name}.pdf", path=f"salidas/{case_id}/{d.name}.pdf"
            )
            for d in state.get("drafts", [])
        ]
    }


# Todos los nodos de agente en su versión falsa (útil para probar la mecánica del grafo).
STUB_NODES: dict[AgentName, Node] = {
    "entrevistador": interviewer,
    "analista_evidencia": evidence,
    "investigador_legal": legal_researcher,
    "estratega": strategist,
    "redactor": drafter,
    "revisor": reviewer,
    "entrega": delivery,
}
