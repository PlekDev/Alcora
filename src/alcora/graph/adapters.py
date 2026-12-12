"""Adaptadores entre `AlcoraState` y los módulos de Persona 3.

Persona 3 escribió `agents/evidence.py`, `agents/drafter.py` y `documents/pdf.py` contra su
propio formato (diccionarios con llaves en español y los modelos de `documents/models.py`),
porque `schemas.py` aún no existía. Aquí se traduce en los dos sentidos para no cambiar el
contrato que ya usan Persona 2 y Persona 4.

Si Persona 3 migra sus nodos a `AlcoraState`, este archivo se puede borrar.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Any

from alcora.agents import drafter as p3_drafter
from alcora.agents import evidence as p3_evidence
from alcora.config import get_settings
from alcora.documents import models as p3
from alcora.documents import pdf as p3_pdf
from alcora.llm import get_chat_model, llm_available
from alcora.models.schemas import (
    AlcoraState,
    Deliverable,
    Draft,
    DraftKind,
    Evidence,
    TimelineEvent,
)

# Persona 3 llama "mensaje" a lo que en schemas.py es "mensaje_corto".
_TO_P3_KIND: dict[DraftKind, p3.Kind] = {
    "carta_requerimiento": "carta_requerimiento",
    "requerimiento_pago": "requerimiento_pago",
    "mensaje_corto": "mensaje",
    "reclamo_proveedor": "reclamo_proveedor",
    "queja_profeco": "queja_profeco",
    "cronologia": "cronologia",
}
_FROM_P3_KIND: dict[p3.Kind, DraftKind] = {v: k for k, v in _TO_P3_KIND.items()}


def _article_number(article: str) -> str:
    """'Artículo 1995, fracción VII' → '1995, fracción VII' (la plantilla ya dice "artículo")."""
    label = article.strip()
    for prefix in ("Artículo ", "artículo ", "Art. "):
        if label.startswith(prefix):
            return label[len(prefix) :]
    return label


def _case_facts(state: AlcoraState) -> dict[str, Any]:
    facts = state.get("case_facts")
    if facts is None:
        return {}
    out: dict[str, Any] = {**facts.extra}
    out.setdefault("ciudad", facts.city)
    if state.get("case_type") == "consumidor":
        out.setdefault("proveedor", facts.counterparty)
    out.setdefault("contraparte", facts.counterparty)
    if facts.end_date:
        out.setdefault("fecha_salida", facts.end_date.isoformat())
        out.setdefault("fecha_servicio", facts.end_date.isoformat())
    return out


def _strategy(state: AlcoraState) -> dict[str, Any]:
    strategy = state.get("strategy")
    if strategy is None:
        return {}
    first_due = next((d.due_date for d in strategy.deadlines if d.due_date), None)
    return {
        "monto": strategy.amount_claimed_mxn,
        "plazo_dias": (first_due - date.today()).days if first_due else None,
        "siguiente_paso": strategy.steps[1] if len(strategy.steps) > 1 else None,
    }


def to_p3_state(state: AlcoraState) -> dict[str, Any]:
    """Traduce `AlcoraState` al diccionario que leen los nodos de Persona 3."""
    case_id = state.get("case_id", "caso")
    review = state.get("review")
    return {
        "case_id": case_id,
        "case_type": state.get("case_type"),
        "files": [f.path for f in state.get("files", [])],
        "out_dir": str(get_settings().output_dir / case_id),
        "case_facts": _case_facts(state),
        "strategy": _strategy(state),
        "user_approval": {"ajustes": {}},
        "legal_basis": [
            {
                "id": c.citation_id,
                "norma": c.law,
                "articulo": _article_number(c.article),
                "texto": c.text,
                "url": c.source_url,
            }
            for c in state.get("legal_basis", [])
        ],
        "review": {
            "comentarios": [i.message for i in review.issues] if review else [],
            "citas_invalidas": [],
        },
        "evidence": [
            p3.Fact(
                id=e.id,
                file=Path(_path_of(state, e.file_id) or e.filename).name,
                page=e.page,
                quote=e.quote,
                text=e.text or e.quote,
                date=e.date,
                amount=e.amount_mxn,
                verified=e.verified,
            )
            for e in state.get("evidence", [])
        ],
        "timeline": [
            p3.Event(
                date=t.date,
                text=t.description,
                amount=t.amount_mxn,
                evidence_ids=t.evidence_ids,
                verified=t.verified,
            )
            for t in state.get("timeline", [])
        ],
        "drafts": [
            p3.Draft(kind=_TO_P3_KIND[d.kind], title=d.title, body=d.body, fmt=d.fmt)
            for d in state.get("drafts", [])
        ],
    }


def _path_of(state: AlcoraState, file_id: str) -> str | None:
    return next((f.path for f in state.get("files", []) if f.id == file_id), None)


def _file_by_name(state: AlcoraState) -> dict[str, tuple[str, str]]:
    """Nombre en disco → (id, nombre original) del archivo subido."""
    return {Path(f.path).name: (f.id, f.filename) for f in state.get("files", [])}


def evidence_from_p3(state: AlcoraState, facts: list[p3.Fact]) -> list[Evidence]:
    by_name = _file_by_name(state)
    out: list[Evidence] = []
    for f in facts:
        file_id, filename = by_name.get(f.file, (f.file, f.file))
        out.append(
            Evidence(
                id=f.id,
                file_id=file_id,
                filename=filename,
                page=f.page,
                quote=f.quote,
                text=f.text,
                date=f.date,
                amount_mxn=f.amount,
                verified=f.verified,
            )
        )
    return out


def timeline_from_p3(events: list[p3.Event]) -> list[TimelineEvent]:
    return [
        TimelineEvent(
            date=e.date,
            description=e.text,
            amount_mxn=e.amount,
            evidence_ids=e.evidence_ids,
            verified=e.verified,
        )
        for e in events
    ]


def drafts_from_p3(state: AlcoraState, drafts: list[p3.Draft]) -> list[Draft]:
    """El redactor de P3 usa toda la cronología y toda la base legal en cada documento."""
    evidence_ids = sorted({i for t in state.get("timeline", []) for i in t.evidence_ids})
    citation_ids = [c.citation_id for c in state.get("legal_basis", [])]
    out: list[Draft] = []
    for d in drafts:
        kind = _FROM_P3_KIND[d.kind]
        short = kind == "mensaje_corto"
        out.append(
            Draft(
                name=kind,
                kind=kind,
                title=d.title,
                body=d.body,
                fmt=d.fmt,
                citation_ids=[] if short else citation_ids,
                evidence_ids=[] if short else evidence_ids,
            )
        )
    return out


def deliverables_from_p3(items: list[p3.Deliverable]) -> list[Deliverable]:
    out: list[Deliverable] = []
    for d in items:
        path = Path(d.path)
        content_type = "text/plain; charset=utf-8" if path.suffix == ".txt" else "application/pdf"
        out.append(
            Deliverable(
                name=_FROM_P3_KIND[d.kind],
                filename=path.name,
                path=str(path),
                content_type=content_type,
            )
        )
    return out


# -- nodos del grafo ---------------------------------------------------------


def evidence_node(state: AlcoraState) -> dict[str, Any]:
    """Analista de evidencia (Persona 3). Sin LLM extrae fechas y montos de PDFs en Python."""
    if not state.get("files"):
        return {"evidence": [], "timeline": []}
    llm = get_chat_model() if llm_available() else None
    out = p3_evidence.make_node(llm)(to_p3_state(state))
    return {
        "evidence": evidence_from_p3(state, out["evidence"]),
        "timeline": timeline_from_p3(out["timeline"]),
    }


def drafter_node(state: AlcoraState) -> dict[str, Any]:
    """Redactor (Persona 3). Sin LLM usa su redacción fija desde la cronología."""
    llm = get_chat_model() if llm_available() else None
    out = p3_drafter.make_node(llm)(to_p3_state(state))
    return {"drafts": drafts_from_p3(state, out["drafts"])}


def delivery_node(state: AlcoraState) -> dict[str, Any]:
    """Entrega (Persona 3): arma los PDFs con anexos numerados."""
    out = p3_pdf.deliver(to_p3_state(state))
    return {"deliverables": deliverables_from_p3(out["deliverables"])}
