"""Agente revisor: valida citas legales, evidencia, montos y fechas en Python."""

from __future__ import annotations

import logging
import re
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Any

from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel, Field

from alcora.llm import load_prompt, structured_call
from alcora.models.schemas import (
    AlcoraState,
    Draft,
    Evidence,
    LegalCitation,
    Review,
    ReviewIssue,
    TimelineEvent,
)
from alcora.rag import LegalFragment, get_fragment_map

log = logging.getLogger(__name__)

_ARTICLE_RE = re.compile(
    r"\bArt(?:[íi]culo|\.)\s+(\d+(?:\s*(?:BIS|TER|QUATER))?)\b",
    re.IGNORECASE,
)
_MONEY_RE = re.compile(r"\$\s*([0-9]{1,3}(?:,[0-9]{3})*(?:\.[0-9]{1,2})?|[0-9]+(?:\.[0-9]{1,2})?)")
_ISO_DATE_RE = re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b")
_DMY_DATE_RE = re.compile(r"\b(\d{2})/(\d{2})/(\d{4})\b")

_PLACEHOLDER_MARKERS = ("(borrador)", "todo:", "pendiente")


class SemanticReview(BaseModel):
    issues: list[ReviewIssue] = Field(default_factory=list)


def _article_number_key(article_label: str) -> str:
    match = _ARTICLE_RE.search(article_label)
    if match:
        return " ".join(match.group(1).upper().split())
    return article_label.strip().upper()


def _check_citations(
    draft: Draft,
    corpus: dict[str, LegalFragment],
    legal_basis: list[LegalCitation],
) -> list[ReviewIssue]:
    issues: list[ReviewIssue] = []
    basis_ids = {c.citation_id for c in legal_basis}

    for cid in draft.citation_ids:
        if cid not in corpus:
            issues.append(
                ReviewIssue(
                    draft_name=draft.name,
                    severity="error",
                    message=f"Cita legal inventada o inexistente en data/legal/: '{cid}'.",
                )
            )
        elif basis_ids and cid not in basis_ids:
            issues.append(
                ReviewIssue(
                    draft_name=draft.name,
                    severity="error",
                    message=(
                        f"La cita '{cid}' no forma parte de la base legal "
                        "investigada para este caso."
                    ),
                )
            )

    allowed_articles = {_article_number_key(corpus[cid].article) for cid in corpus}
    case_articles = (
        {_article_number_key(c.article) for c in legal_basis} if legal_basis else allowed_articles
    )

    for match in _ARTICLE_RE.finditer(draft.body):
        art_num = " ".join(match.group(1).upper().split())
        if art_num not in allowed_articles:
            issues.append(
                ReviewIssue(
                    draft_name=draft.name,
                    severity="error",
                    message=(
                        f"El texto menciona 'Artículo {art_num}', pero no existe en la base legal "
                        "verificada (data/legal/)."
                    ),
                )
            )
        elif legal_basis and art_num not in case_articles:
            issues.append(
                ReviewIssue(
                    draft_name=draft.name,
                    severity="error",
                    message=(
                        f"El texto menciona 'Artículo {art_num}', el cual no fue seleccionado en "
                        "legal_basis para este caso."
                    ),
                )
            )

    return issues


def _check_draft_evidence(
    draft: Draft,
    evidence_ids: set[str],
) -> list[ReviewIssue]:
    issues: list[ReviewIssue] = []
    for eid in draft.evidence_ids:
        if eid not in evidence_ids:
            issues.append(
                ReviewIssue(
                    draft_name=draft.name,
                    severity="error",
                    message=f"Referencia a evidencia inexistente: '{eid}'.",
                )
            )
    if evidence_ids and draft.kind != "mensaje_corto" and not draft.evidence_ids:
        issues.append(
            ReviewIssue(
                draft_name=draft.name,
                severity="error",
                message=(
                    "El borrador debe referenciar al menos un evidence_id que respalde los hechos."
                ),
            )
        )
    return issues


def _check_timeline_evidence(
    timeline: list[TimelineEvent],
    evidence_ids: set[str],
) -> list[ReviewIssue]:
    issues: list[ReviewIssue] = []
    for idx, event in enumerate(timeline, start=1):
        if not event.evidence_ids:
            issues.append(
                ReviewIssue(
                    draft_name="cronologia",
                    severity="error",
                    message=f"El hecho #{idx} ('{event.description[:50]}') no tiene evidence_ids.",
                )
            )
            continue
        for eid in event.evidence_ids:
            if eid not in evidence_ids:
                issues.append(
                    ReviewIssue(
                        draft_name="cronologia",
                        severity="error",
                        message=f"El hecho #{idx} referencia evidencia inexistente '{eid}'.",
                    )
                )
    return issues


def _parse_money(raw: str) -> Decimal | None:
    try:
        return Decimal(raw.replace(",", ""))
    except InvalidOperation:
        return None


def _check_amounts(
    draft: Draft,
    expected_amount: Decimal | None,
    timeline: list[TimelineEvent],
) -> list[ReviewIssue]:
    if expected_amount is None or expected_amount <= Decimal("0"):
        return []
    found = [
        amt for m in _MONEY_RE.finditer(draft.body) if (amt := _parse_money(m.group(1))) is not None
    ]
    if not found:
        return []

    allowed = {
        expected_amount,
        (expected_amount * Decimal("0.20")).quantize(Decimal("0.01")),
        (expected_amount * Decimal("1.20")).quantize(Decimal("0.01")),
    }
    for event in timeline:
        if event.amount_mxn is not None and event.amount_mxn > 0:
            allowed.add(event.amount_mxn)

    issues: list[ReviewIssue] = []
    for amt in found:
        if not any(abs(amt - ok) <= Decimal("0.01") for ok in allowed):
            issues.append(
                ReviewIssue(
                    draft_name=draft.name,
                    severity="error",
                    message=(
                        f"El monto ${amt:,.2f} en el borrador no coincide con el monto esperado "
                        f"(${expected_amount:,.2f})."
                    ),
                )
            )
    return issues


def _check_dates(draft: Draft) -> list[ReviewIssue]:
    issues: list[ReviewIssue] = []
    for m in _ISO_DATE_RE.finditer(draft.body):
        y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
        try:
            parsed = date(y, mo, d)
        except ValueError:
            issues.append(
                ReviewIssue(
                    draft_name=draft.name,
                    severity="error",
                    message=f"Fecha inválida en el borrador: '{m.group(0)}'.",
                )
            )
            continue
        if parsed.year < 1990 or parsed.year > date.today().year + 5:
            issues.append(
                ReviewIssue(
                    draft_name=draft.name,
                    severity="error",
                    message=f"Fecha fuera de rango razonable: '{m.group(0)}'.",
                )
            )

    for m in _DMY_DATE_RE.finditer(draft.body):
        d, mo, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
        try:
            date(y, mo, d)
        except ValueError:
            issues.append(
                ReviewIssue(
                    draft_name=draft.name,
                    severity="error",
                    message=f"Fecha inválida en el borrador: '{m.group(0)}'.",
                )
            )
    return issues


def _check_body_completeness(draft: Draft) -> list[ReviewIssue]:
    lowered = draft.body.strip().lower()
    if not lowered or any(marker in lowered for marker in _PLACEHOLDER_MARKERS):
        return [
            ReviewIssue(
                draft_name=draft.name,
                severity="error",
                message="El borrador está vacío o contiene marcadores pendientes.",
            )
        ]
    return []


def review_case(
    state: AlcoraState,
    corpus: dict[str, LegalFragment] | None = None,
    *,
    use_llm: bool = False,
) -> Review:
    """Ejecuta todas las validaciones deterministas en Python y opcionalmente revisión LLM."""
    fragments = corpus if corpus is not None else get_fragment_map()
    drafts = state.get("drafts", [])
    evidence_list: list[Evidence] = state.get("evidence", [])
    evidence_ids = {e.id for e in evidence_list}
    legal_basis = state.get("legal_basis", [])
    timeline = state.get("timeline", [])
    strategy = state.get("strategy")
    facts = state.get("case_facts")
    expected_amount = (
        strategy.amount_claimed_mxn
        if strategy and strategy.amount_claimed_mxn is not None
        else (facts.amount_mxn if facts else None)
    )

    issues: list[ReviewIssue] = []
    if not drafts:
        issues.append(
            ReviewIssue(
                draft_name="general",
                severity="error",
                message="No se generaron borradores para revisar.",
            )
        )

    issues.extend(_check_timeline_evidence(timeline, evidence_ids))

    for draft in drafts:
        issues.extend(_check_body_completeness(draft))
        issues.extend(_check_citations(draft, fragments, legal_basis))
        issues.extend(_check_draft_evidence(draft, evidence_ids))
        issues.extend(_check_amounts(draft, expected_amount, timeline))
        issues.extend(_check_dates(draft))

    if use_llm and not any(i.severity == "error" for i in issues) and drafts:
        try:
            prompt_body = (
                f"Hechos: {facts.model_dump_json() if facts else '{}'}\n"
                f"Borradores: {[d.model_dump(mode='json') for d in drafts]}"
            )
            semantic = structured_call(
                SemanticReview,
                [
                    SystemMessage(content=load_prompt("reviewer")),
                    HumanMessage(content=prompt_body),
                ],
            )
            issues.extend(semantic.issues)
        except Exception:
            log.exception("Revisión semántica LLM omitida; se conservan validaciones Python")

    approved = not any(issue.severity == "error" for issue in issues)
    return Review(approved=approved, issues=issues)


def reviewer(state: AlcoraState) -> dict[str, Any]:
    """Nodo revisor del grafo de Alcora."""
    return {"review": review_case(state)}
