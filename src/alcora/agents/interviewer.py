"""Agente entrevistador: recopila datos mínimos del caso sin repetir preguntas."""

from __future__ import annotations

import logging
import unicodedata
from datetime import date
from decimal import Decimal
from typing import Any, Literal

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from pydantic import BaseModel, Field

from alcora.agents.classifier import classify_keywords
from alcora.llm import load_prompt, structured_call
from alcora.models.schemas import AlcoraState, CaseFacts

log = logging.getLogger(__name__)

CaseHint = Literal["renta", "consumidor", "fuera_de_alcance", "desconocido"]

_JALISCO_CITIES = {
    "guadalajara",
    "zapopan",
    "tlaquepaque",
    "san pedro tlaquepaque",
    "tonala",
    "tlajomulco",
    "tlajomulco de zuniga",
    "el salto",
    "puerto vallarta",
    "chapala",
    "tepatitlan",
    "lagos de moreno",
    "ocotlan",
}


class InterviewerOutput(BaseModel):
    """Salida estructurada que extrae el LLM en cada turno de entrevista."""

    case_hint: CaseHint = "desconocido"
    summary: str = ""
    state: str | None = None
    city: str | None = None
    counterparty: str | None = None
    amount_mxn: Decimal | None = None
    start_date: date | None = None
    end_date: date | None = None
    extra: dict[str, str] = Field(default_factory=dict)
    follow_up_question: str = ""


def _normalize(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text.lower())
    return "".join(c for c in decomposed if not unicodedata.combining(c))


def _infer_state(facts: CaseFacts) -> CaseFacts:
    if facts.state:
        return facts
    if facts.city and _normalize(facts.city).strip() in _JALISCO_CITIES:
        return facts.model_copy(update={"state": "Jalisco"})
    return facts


def merge_case_facts(existing: CaseFacts | None, extracted: InterviewerOutput) -> CaseFacts:
    """Combina hechos previos con los recién extraídos sin sobrescribir datos válidos."""
    base = existing or CaseFacts()
    merged_extra = {**base.extra, **{k: v for k, v in extracted.extra.items() if v}}
    merged = CaseFacts(
        summary=extracted.summary.strip() or base.summary,
        state=extracted.state or base.state,
        city=extracted.city or base.city,
        counterparty=extracted.counterparty or base.counterparty,
        amount_mxn=extracted.amount_mxn if extracted.amount_mxn is not None else base.amount_mxn,
        start_date=extracted.start_date or base.start_date,
        end_date=extracted.end_date or base.end_date,
        extra=merged_extra,
    )
    return _infer_state(merged)


def compute_missing_info(facts: CaseFacts, case_hint: CaseHint) -> list[str]:
    """Determina en Python los datos mínimos que aún faltan según el tipo de caso."""
    if case_hint == "fuera_de_alcance":
        return []

    if case_hint == "desconocido":
        if not facts.summary.strip():
            return [
                "descripción de tu problema (si es sobre renta en Jalisco o una compra/servicio)"
            ]
        return ["confirmar si el problema es sobre un contrato de renta o una compra/servicio"]

    missing: list[str] = []
    if case_hint == "renta":
        if not facts.state and not facts.city:
            missing.append("ciudad y estado donde está el inmueble")
        if facts.amount_mxn is None and "monto" not in facts.extra:
            missing.append("monto del depósito en garantía (en pesos)")
        if not facts.counterparty and "arrendador" not in facts.extra:
            missing.append("nombre del arrendador o inmobiliaria")
        if facts.end_date is None and "fecha_salida" not in facts.extra:
            missing.append("fecha aproximada en que entregaste el inmueble")
        return missing

    # consumidor
    if not facts.summary.strip():
        missing.append("qué ocurrió con el producto o servicio")
    if not facts.counterparty and "proveedor" not in facts.extra:
        missing.append("nombre de la tienda o proveedor")
    if facts.amount_mxn is None and "monto" not in facts.extra:
        missing.append("monto pagado o cobro reclamado (en pesos)")
    if facts.start_date is None and "fecha_compra" not in facts.extra:
        missing.append("fecha aproximada de la compra o del cobro")
    return missing


def _conversation_text(state: AlcoraState) -> str:
    parts: list[str] = []
    for msg in state.get("messages", []):
        if isinstance(msg.content, str) and msg.content.strip():
            role = "Usuario" if msg.type == "human" else "Alcora"
            parts.append(f"{role}: {msg.content}")
    return "\n".join(parts)


def _human_text(state: AlcoraState) -> str:
    return "\n".join(
        msg.content
        for msg in state.get("messages", [])
        if msg.type == "human" and isinstance(msg.content, str)
    )


def _build_question(missing_info: list[str], llm_question: str) -> str:
    if not missing_info:
        return (
            "Gracias, ya tengo la información mínima necesaria. "
            "Voy a analizar tu caso y preparar la ruta sugerida."
        )
    if len(missing_info) == 1:
        fallback = f"Para continuar, ¿me podrías compartir el siguiente dato: {missing_info[0]}?"
    else:
        bullets = "\n".join(f"- {item}" for item in missing_info)
        fallback = f"Para preparar tu caso necesito unos datos más:\n{bullets}"
    cleaned = llm_question.strip()
    if cleaned and all(
        any(tok in _normalize(cleaned) for tok in _normalize(item).split() if len(tok) >= 4)
        for item in missing_info
    ):
        return cleaned
    return fallback


def interviewer(state: AlcoraState) -> dict[str, Any]:
    """Nodo entrevistador: extrae hechos, calcula faltantes y responde al usuario."""
    existing_facts = state.get("case_facts")
    human_only = _human_text(state)
    kw_hint = classify_keywords(human_only)

    if kw_hint == "fuera_de_alcance":
        summary = (existing_facts.summary if existing_facts else "") or human_only.strip()
        facts = CaseFacts(
            **(existing_facts.model_dump() if existing_facts else {}),
        )
        if not facts.summary:
            facts = facts.model_copy(update={"summary": summary})
        return {
            "case_facts": facts,
            "missing_info": [],
            "messages": [
                AIMessage(
                    content="Gracias por contarnos tu situación. Revisaré si Alcora puede ayudarte."
                )
            ],
        }

    facts_json = existing_facts.model_dump_json() if existing_facts else "{}"
    convo = _conversation_text(state)
    user_prompt = f"Hechos acumulados hasta ahora (JSON):\n{facts_json}\n\nConversación:\n{convo}"

    try:
        extracted = structured_call(
            InterviewerOutput,
            [
                SystemMessage(content=load_prompt("interviewer")),
                HumanMessage(content=user_prompt),
            ],
        )
    except Exception:
        log.exception("El entrevistador LLM falló; se usa extracción mínima por palabras clave")
        extracted = InterviewerOutput(
            case_hint=kw_hint or "desconocido",
            summary=human_only.strip(),
        )

    effective_hint: CaseHint = extracted.case_hint
    if effective_hint == "desconocido" and kw_hint is not None:
        effective_hint = kw_hint

    merged_facts = merge_case_facts(existing_facts, extracted)
    missing = compute_missing_info(merged_facts, effective_hint)
    reply = _build_question(missing, extracted.follow_up_question)

    return {
        "case_facts": merged_facts,
        "missing_info": missing,
        "messages": [AIMessage(content=reply)],
    }
