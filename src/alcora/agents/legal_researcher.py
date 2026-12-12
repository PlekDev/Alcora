"""Agente investigador legal: consulta la base verificada (`data/legal/`) vía RAG."""

from __future__ import annotations

from typing import Any, Literal

from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel, Field

from alcora.llm import load_prompt, try_structured_call
from alcora.models.schemas import AlcoraState, CaseFacts, LegalCitation
from alcora.rag import LegalFragment, LegalRetriever


class CitationPick(BaseModel):
    citation_id: str
    relevance: str = ""


class SelectedCitations(BaseModel):
    selected: list[CitationPick] = Field(default_factory=list)


def _build_query(case_type: str, facts: CaseFacts | None) -> str:
    parts: list[str] = [case_type]
    if facts is not None:
        if facts.summary:
            parts.append(facts.summary)
        if facts.state:
            parts.append(facts.state)
        if facts.extra:
            parts.extend(f"{k} {v}" for k, v in facts.extra.items())
    return " ".join(parts).strip()


def _format_candidates(candidates: list[LegalFragment]) -> str:
    lines: list[str] = []
    for frag in candidates:
        lines.append(
            f"- citation_id: {frag.citation_id}\n"
            f"  norma: {frag.law}\n"
            f"  articulo: {frag.article}\n"
            f"  titulo: {frag.title}\n"
            f"  texto: {frag.text}"
        )
    return "\n".join(lines)


def legal_researcher(
    state: AlcoraState,
    retriever: LegalRetriever | None = None,
) -> dict[str, Any]:
    """Recupera citas legales literales y verificadas de `data/legal/fuentes.json`."""
    case_type = state.get("case_type")
    if case_type not in ("renta", "consumidor", "servicios"):
        return {"legal_basis": []}

    typed_case: Literal["renta", "consumidor", "servicios"] = case_type
    facts = state.get("case_facts")
    query = _build_query(typed_case, facts)

    rag = retriever or LegalRetriever()
    candidates = rag.search(query, case_type=typed_case, top_k=8)
    if not candidates:
        return {"legal_basis": []}

    by_id = {frag.citation_id: frag for frag in candidates}
    prompt_body = (
        f"Tipo de caso: {typed_case}\n"
        f"Hechos: {facts.model_dump_json() if facts else '{}'}\n\n"
        f"Fragmentos legales verificados disponibles:\n{_format_candidates(candidates)}"
    )

    citations: list[LegalCitation] = []
    picks = try_structured_call(
        SelectedCitations,
        [
            SystemMessage(content=load_prompt("legal_researcher")),
            HumanMessage(content=prompt_body),
        ],
    )
    if picks is not None:
        seen: set[str] = set()
        for pick in picks.selected:
            frag = by_id.get(pick.citation_id)
            if frag is None or frag.citation_id in seen:
                continue
            seen.add(frag.citation_id)
            citations.append(frag.to_citation(relevance=pick.relevance.strip() or frag.title))

    if not citations:
        citations = [frag.to_citation(relevance=frag.title) for frag in candidates[:4]]

    return {"legal_basis": citations}
