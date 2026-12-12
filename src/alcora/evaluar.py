"""Evaluación del sistema contra el conjunto de prueba en `evaluacion/casos.json`."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from langchain_core.language_models import FakeListChatModel
from langchain_core.messages import HumanMessage
from pydantic import BaseModel, Field

from alcora.agents.classifier import classify_text
from alcora.agents.legal_researcher import legal_researcher
from alcora.agents.reviewer import review_case
from alcora.agents.strategist import strategist
from alcora.llm import set_chat_model
from alcora.models.schemas import (
    AlcoraState,
    CaseFacts,
    CaseType,
    Draft,
    DraftKind,
    Evidence,
    LegalCitation,
    Strategy,
    TimelineEvent,
)
from alcora.rag import LegalRetriever, get_fragment_map

DEFAULT_CASES_PATH = Path(__file__).resolve().parents[2] / "evaluacion" / "casos.json"


class EvalCase(BaseModel):
    id: str
    expected_type: CaseType
    messages: list[str]
    facts: CaseFacts
    expected_citations: list[str] = Field(default_factory=list)
    expected_deliverables: list[DraftKind] = Field(default_factory=list)


@dataclass(frozen=True)
class CaseEvalResult:
    case_id: str
    expected_type: CaseType
    predicted_type: CaseType
    classifier_ok: bool
    citations_ok: bool
    strategy_ok: bool
    reviewer_rejects_invented: bool
    citation_ids: list[str]


@dataclass(frozen=True)
class EvaluationReport:
    total: int
    classifier_hits: int
    citations_hits: int
    strategy_hits: int
    reviewer_hits: int
    results: list[CaseEvalResult]

    @property
    def classifier_accuracy(self) -> float:
        return self.classifier_hits / self.total if self.total else 0.0


def load_eval_cases(path: Path | None = None) -> list[EvalCase]:
    target = path or DEFAULT_CASES_PATH
    raw = json.loads(target.read_text(encoding="utf-8"))
    items = raw.get("casos", []) if isinstance(raw, dict) else raw
    return [EvalCase.model_validate(item) for item in items]


def _has_real_api_key() -> bool:
    return any(
        bool(os.environ.get(var))
        for var in ("ANTHROPIC_API_KEY", "OPENAI_API_KEY", "GOOGLE_API_KEY")
    )


def _evaluate_single_case(
    case: EvalCase,
    retriever: LegalRetriever,
    corpus_ids: set[str],
) -> CaseEvalResult:
    full_text = f"{case.facts.summary}\n" + "\n".join(case.messages)
    predicted_type = classify_text(full_text)
    classifier_ok = predicted_type == case.expected_type

    state: AlcoraState = {
        "case_id": case.id,
        "messages": [HumanMessage(content=m) for m in case.messages],
        "case_facts": case.facts,
        "case_type": predicted_type,
    }

    legal_out = legal_researcher(state, retriever=retriever)
    citations: list[LegalCitation] = legal_out.get("legal_basis", [])
    returned_ids = [c.citation_id for c in citations]
    all_verified = all(cid in corpus_ids for cid in returned_ids)

    if case.expected_type == "fuera_de_alcance":
        citations_ok = all_verified and len(returned_ids) == 0
    else:
        citations_ok = (
            all_verified
            and bool(returned_ids)
            and any(cid in case.expected_citations for cid in returned_ids)
        )

    state["legal_basis"] = citations
    strat_out = strategist(state)
    strategy: Strategy = strat_out["strategy"]

    if case.expected_type == "fuera_de_alcance":
        strategy_ok = strategy.deliverables == []
    else:
        strategy_ok = (
            strategy.deliverables == case.expected_deliverables
            and bool(strategy.steps)
            and bool(strategy.deadlines)
        )

    # Verifica que el revisor rechaza citas inventadas
    ev = Evidence(
        id="ev-1",
        file_id="f-1",
        filename="prueba.pdf",
        page=1,
        quote="Constancia de prueba",
    )
    tl = TimelineEvent(
        date=case.facts.start_date or date.today(),
        description="Hecho de prueba",
        amount_mxn=case.facts.amount_mxn,
        evidence_ids=["ev-1"],
    )
    bad_draft = Draft(
        name="borrador_prueba",
        kind=case.expected_deliverables[0] if case.expected_deliverables else "cronologia",
        title="Borrador",
        body="Con fundamento en el Artículo 9999 inventado.",
        citation_ids=["cita-inventada-9999"],
        evidence_ids=["ev-1"],
    )
    bad_review = review_case(
        {
            **state,
            "strategy": strategy,
            "evidence": [ev],
            "timeline": [tl],
            "drafts": [bad_draft],
        }
    )
    reviewer_rejects_invented = not bad_review.approved

    return CaseEvalResult(
        case_id=case.id,
        expected_type=case.expected_type,
        predicted_type=predicted_type,
        classifier_ok=classifier_ok,
        citations_ok=citations_ok,
        strategy_ok=strategy_ok,
        reviewer_rejects_invented=reviewer_rejects_invented,
        citation_ids=returned_ids,
    )


def run_evaluation(
    cases_path: Path | None = None,
    *,
    offline: bool | None = None,
) -> EvaluationReport:
    """Corre la batería de evaluación sobre `evaluacion/casos.json`."""
    use_offline = (not _has_real_api_key()) if offline is None else offline
    if use_offline:
        set_chat_model(FakeListChatModel(responses=["{}"] * 50))

    try:
        cases = load_eval_cases(cases_path)
        retriever = LegalRetriever()
        corpus_ids = set(get_fragment_map().keys())
        results = [_evaluate_single_case(c, retriever, corpus_ids) for c in cases]
    finally:
        if use_offline:
            set_chat_model(None)

    return EvaluationReport(
        total=len(results),
        classifier_hits=sum(1 for r in results if r.classifier_ok),
        citations_hits=sum(1 for r in results if r.citations_ok),
        strategy_hits=sum(1 for r in results if r.strategy_ok),
        reviewer_hits=sum(1 for r in results if r.reviewer_rejects_invented),
        results=results,
    )


def format_report(report: EvaluationReport) -> str:
    lines = [
        "=== Reporte de evaluación Alcora ===",
        f"Casos evaluados: {report.total}",
        f"Clasificador: {report.classifier_hits}/{report.total} ({report.classifier_accuracy:.0%})",
        f"Citas verificadas (RAG): {report.citations_hits}/{report.total}",
        f"Estrategia coherente: {report.strategy_hits}/{report.total}",
        f"Revisor bloquea citas inventadas: {report.reviewer_hits}/{report.total}",
        "",
    ]
    for r in report.results:
        status = (
            "OK"
            if (
                r.classifier_ok and r.citations_ok and r.strategy_ok and r.reviewer_rejects_invented
            )
            else "FALLO"
        )
        lines.append(
            f"- [{status}] {r.case_id:<20} esperado={r.expected_type:<17} "
            f"obtenido={r.predicted_type:<17} citas={r.citation_ids}"
        )
    return "\n".join(lines)


def main() -> None:
    report = run_evaluation()
    print(format_report(report))
    if (
        report.classifier_hits < report.total
        or report.citations_hits < report.total
        or report.strategy_hits < report.total
        or report.reviewer_hits < report.total
    ):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
