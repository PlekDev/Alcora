"""Agente estratega: propone ruta, monto, plazos calculados en Python y riesgos."""

from __future__ import annotations

import unicodedata
from datetime import date, timedelta
from decimal import Decimal
from typing import Any

from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel, Field

from alcora.llm import load_prompt, try_structured_call
from alcora.models.schemas import (
    AlcoraState,
    CaseFacts,
    Deadline,
    DraftKind,
    LegalCitation,
    Strategy,
    TimelineEvent,
)

DELIVERABLES_BY_TYPE: dict[str, list[DraftKind]] = {
    "renta": ["carta_requerimiento", "cronologia", "mensaje_corto"],
    "consumidor": ["reclamo_proveedor", "queja_profeco", "cronologia"],
    "servicios": ["requerimiento_pago", "cronologia", "mensaje_corto"],
}

HIGH_AMOUNT_THRESHOLD_MXN = Decimal("200000")


class StrategyDraft(BaseModel):
    summary: str = ""
    steps: list[str] = Field(default_factory=list)
    risks: list[str] = Field(default_factory=list)


def _normalize(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text.lower())
    return "".join(c for c in decomposed if not unicodedata.combining(c))


def _add_one_year(origin: date) -> date:
    try:
        return origin.replace(year=origin.year + 1)
    except ValueError:
        return origin.replace(year=origin.year + 1, day=28)


def _pick_citation_id(legal_basis: list[LegalCitation], preferred: list[str]) -> str | None:
    available = {c.citation_id for c in legal_basis}
    for cid in preferred:
        if cid in available:
            return cid
    return None


def compute_amount_claimed(
    facts: CaseFacts | None,
    timeline: list[TimelineEvent],
) -> Decimal | None:
    """Calcula en Python el monto a reclamar en MXN a partir de hechos y cronología."""
    if facts is not None and facts.amount_mxn is not None and facts.amount_mxn > Decimal("0"):
        return facts.amount_mxn
    amounts = [e.amount_mxn for e in timeline if e.amount_mxn is not None and e.amount_mxn > 0]
    if amounts:
        return max(amounts)
    return facts.amount_mxn if facts is not None else None


def compute_deadlines(
    case_type: str,
    facts: CaseFacts | None,
    legal_basis: list[LegalCitation],
    reference_date: date | None = None,
) -> list[Deadline]:
    """Calcula plazos clave en Python según el tipo de caso y citas disponibles."""
    today = reference_date or date.today()
    if case_type == "renta":
        return [
            Deadline(
                description=(
                    "Plazo sugerido de respuesta tras entregar la carta de requerimiento (10 días)"
                ),
                due_date=today + timedelta(days=10),
                citation_id=_pick_citation_id(legal_basis, ["ccjal-1995-vii", "ccjal-2008"]),
            ),
            Deadline(
                description=(
                    "Solicitar conciliación ante el Instituto de Justicia Alternativa "
                    "del Estado de Jalisco (IJA) si no hay devolución ni acuerdo"
                ),
                due_date=today + timedelta(days=15),
                citation_id=_pick_citation_id(legal_basis, ["ccjal-2002"]),
            ),
        ]

    if case_type == "consumidor":
        deadlines = [
            Deadline(
                description=(
                    "Plazo legal para que el proveedor atienda la reclamación directa "
                    "(15 días, Art. 93 LFPC)"
                ),
                due_date=today + timedelta(days=15),
                citation_id=_pick_citation_id(legal_basis, ["lfpc-93"]),
            ),
        ]
        if facts is not None and facts.start_date is not None:
            deadlines.append(
                Deadline(
                    description=(
                        "Fecha límite de un año desde la compra para presentar reclamación ante "
                        "Profeco (Art. 105 LFPC)"
                    ),
                    due_date=_add_one_year(facts.start_date),
                    citation_id=_pick_citation_id(legal_basis, ["lfpc-105"]),
                )
            )
        else:
            deadlines.append(
                Deadline(
                    description=(
                        "Término de un año para presentar reclamación ante Profeco (Art. 105 LFPC)"
                    ),
                    due_date=None,
                    citation_id=_pick_citation_id(legal_basis, ["lfpc-105"]),
                )
            )
        return deadlines

    if case_type == "servicios":
        return [
            Deadline(
                description=(
                    "Plazo sugerido de pago tras entregar la carta de requerimiento (10 días)"
                ),
                due_date=today + timedelta(days=10),
                citation_id=_pick_citation_id(legal_basis, ["ccjal-2271", "ccjal-2284"]),
            ),
            Deadline(
                description=(
                    "Solicitar conciliación ante el Instituto de Justicia Alternativa "
                    "del Estado de Jalisco (IJA) si no hay pago ni acuerdo"
                ),
                due_date=today + timedelta(days=15),
                citation_id=_pick_citation_id(legal_basis, ["ccjal-2274"]),
            ),
        ]

    return []


def default_steps(case_type: str) -> list[str]:
    if case_type == "renta":
        return [
            (
                "Enviar carta de requerimiento formal y mensaje corto al arrendador "
                "solicitando la devolución del saldo."
            ),
            (
                "Si no responde o no hay acuerdo, solicitar conciliación gratuita ante el "
                "Instituto de Justicia Alternativa del Estado de Jalisco (IJA)."
            ),
            (
                "Si fracasa la conciliación, valorar demanda por la vía civil en Jalisco "
                "con asesoría legal."
            ),
        ]
    if case_type == "consumidor":
        return [
            (
                "Presentar reclamo directo por escrito al proveedor adjuntando comprobantes "
                "de pago y comunicaciones."
            ),
            "Si el proveedor no resuelve en 15 días, presentar el borrador de queja ante Profeco.",
            (
                "Participar en la audiencia de conciliación ante Profeco para exigir "
                "reposición, reembolso o bonificación."
            ),
        ]
    if case_type == "servicios":
        return [
            (
                "Enviar carta formal de requerimiento de pago y mensaje corto al contratador "
                "adjuntando evidencia de los servicios o entregables cumplidos."
            ),
            (
                "Si no paga ni responde en 10 días, solicitar conciliación gratuita ante el "
                "Instituto de Justicia Alternativa del Estado de Jalisco (IJA)."
            ),
            (
                "Si no hay acuerdo, valorar la vía civil en Jalisco (o el Centro de Conciliación "
                "Laboral si existió relación laboral subordinada)."
            ),
        ]
    return ["Consultar asesoría jurídica profesional."]


def default_risks(
    case_type: str,
    facts: CaseFacts | None,
    amount_claimed: Decimal | None,
) -> list[str]:
    risks: list[str] = []
    if case_type == "renta":
        if facts is not None and facts.state and "jalisco" not in _normalize(facts.state):
            risks.append(
                "La cobertura de renta de Alcora es solo para Jalisco "
                f"(el caso menciona '{facts.state}')."
            )
        risks.append(
            "El arrendador podría alegar daños más allá del desgaste natural "
            "o adeudos de servicios pendientes."
        )
    elif case_type == "consumidor":
        risks.append(
            "El proveedor puede rechazar reclamaciones si no se cuenta con "
            "comprobante de compra o datos de contacto."
        )
    elif case_type == "servicios":
        if facts is not None and facts.state and "jalisco" not in _normalize(facts.state):
            risks.append(
                "La cobertura civil de Alcora es solo para Jalisco "
                f"(el caso menciona '{facts.state}')."
            )
        risks.append(
            "El contratador podría alegar inconformidad con el servicio o falta de contrato "
            "escrito; reúne mensajes, entregables y comprobantes de realización."
        )
        risks.append(
            "Si existió subordinación laboral (horario fijo, jefe directo), corresponde acudir "
            "al Centro de Conciliación Laboral en lugar de la vía civil."
        )
    if amount_claimed is not None and amount_claimed > HIGH_AMOUNT_THRESHOLD_MXN:
        risks.append(
            "El monto en disputa es alto; se recomienda acompañar el trámite "
            "con asesoría de un abogado."
        )
    risks.append("Alcora es una herramienta de autogestión y no sustituye a un abogado.")
    return risks


def strategist(state: AlcoraState) -> dict[str, Any]:
    """Nodo estratega: arma ruta, montos, plazos y riesgos para aprobación."""
    case_type = state.get("case_type", "fuera_de_alcance")
    facts = state.get("case_facts")
    timeline = state.get("timeline", [])
    legal_basis = state.get("legal_basis", [])
    user_approval = state.get("user_approval")

    amount_claimed = compute_amount_claimed(facts, timeline)
    deadlines = compute_deadlines(case_type, facts, legal_basis)
    deliverables = DELIVERABLES_BY_TYPE.get(case_type, [])
    base_steps = default_steps(case_type)
    base_risks = default_risks(case_type, facts, amount_claimed)

    comments_block = ""
    if user_approval is not None and not user_approval.approved and user_approval.comments:
        comments_block = (
            f"\nComentarios del usuario al rechazar la versión anterior: {user_approval.comments}\n"
        )

    citations_summary = [f"{c.citation_id} ({c.law}, {c.article})" for c in legal_basis]
    prompt_body = (
        f"Tipo de caso: {case_type}\n"
        f"Hechos: {facts.model_dump_json() if facts else '{}'}\n"
        f"Monto calculado (MXN): {amount_claimed}\n"
        f"Eventos en cronología: {len(timeline)}\n"
        f"Citas legales disponibles: {citations_summary}\n"
        f"Plazos calculados: {[d.model_dump(mode='json') for d in deadlines]}\n"
        f"{comments_block}"
    )

    summary = f"Ruta recomendada para tu caso de {case_type} " + (
        f"por ${amount_claimed:,.2f} MXN." if amount_claimed is not None else "."
    )
    steps = base_steps
    risks = base_risks

    draft = try_structured_call(
        StrategyDraft,
        [
            SystemMessage(content=load_prompt("strategist")),
            HumanMessage(content=prompt_body),
        ],
    )
    if draft is not None:
        if draft.summary.strip():
            summary = draft.summary.strip()
        if draft.steps:
            steps = [s.strip() for s in draft.steps if s.strip()]
        if draft.risks:
            merged_risks = [r.strip() for r in draft.risks if r.strip()]
            for mandatory in base_risks:
                if mandatory not in merged_risks:
                    merged_risks.append(mandatory)
            risks = merged_risks

    return {
        "strategy": Strategy(
            summary=summary,
            steps=steps,
            amount_claimed_mxn=amount_claimed,
            deadlines=deadlines,
            risks=risks,
            deliverables=deliverables,
        )
    }
