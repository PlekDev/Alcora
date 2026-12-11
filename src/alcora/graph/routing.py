"""Aristas condicionales del grafo."""

from __future__ import annotations

from typing import Literal

from alcora.config import get_settings
from alcora.models.schemas import AlcoraState


def after_interviewer(state: AlcoraState) -> Literal["clasificador", "__end__"]:
    """Si faltan datos, termina el turno y espera el siguiente mensaje del usuario."""
    return "__end__" if state.get("missing_info") else "clasificador"


def after_classifier(
    state: AlcoraState,
) -> Literal["derivacion"] | list[Literal["analista_evidencia", "investigador_legal"]]:
    """Fuera de alcance → derivación. Si no, evidencia ∥ investigación legal."""
    if state.get("case_type") == "fuera_de_alcance":
        return "derivacion"
    return ["analista_evidencia", "investigador_legal"]


def after_approval(state: AlcoraState) -> Literal["redactor", "estratega"]:
    """Si el usuario no aprueba, el estratega ajusta con sus comentarios."""
    approval = state.get("user_approval")
    return "redactor" if approval is not None and approval.approved else "estratega"


def review_rounds(state: AlcoraState) -> int:
    return sum(1 for t in state.get("trace", []) if t.agent == "revisor" and t.status == "listo")


def after_reviewer(state: AlcoraState) -> Literal["entrega", "redactor"]:
    """Rechazo → redactor, máximo `max_review_rounds` vueltas; luego se entrega igual."""
    review = state.get("review")
    if review is not None and review.approved:
        return "entrega"
    if review_rounds(state) >= get_settings().max_review_rounds:
        return "entrega"
    return "redactor"
