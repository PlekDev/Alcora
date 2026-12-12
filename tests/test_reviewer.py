from datetime import date
from decimal import Decimal

from alcora.agents.reviewer import reviewer
from alcora.models.schemas import (
    CaseFacts,
    Draft,
    Evidence,
    Strategy,
    TimelineEvent,
)
from alcora.rag import get_fragment_map


def _base_valid_state() -> dict[str, object]:
    fmap = get_fragment_map()
    return {
        "case_type": "renta",
        "case_facts": CaseFacts(
            summary="Depósito no devuelto",
            state="Jalisco",
            city="Guadalajara",
            amount_mxn=Decimal("12000"),
        ),
        "evidence": [
            Evidence(
                id="ev-1",
                file_id="f-1",
                filename="contrato.pdf",
                page=1,
                quote="Depósito en garantía de $12,000.00",
            )
        ],
        "timeline": [
            TimelineEvent(
                date=date(2026, 10, 1),
                description="Entrega del inmueble",
                amount_mxn=Decimal("12000"),
                evidence_ids=["ev-1"],
            )
        ],
        "legal_basis": [fmap["ccjal-1995-vii"].to_citation()],
        "strategy": Strategy(
            summary="Requerimiento",
            steps=["Enviar carta"],
            amount_claimed_mxn=Decimal("12000"),
            deliverables=["carta_requerimiento"],
        ),
    }


def test_revisor_aprueba_borrador_valido() -> None:
    state = _base_valid_state()
    state["drafts"] = [
        Draft(
            name="carta_requerimiento",
            kind="carta_requerimiento",
            title="Carta de requerimiento",
            body=(
                "Con fecha 2026-10-15 solicito la devolución de $12,000.00 MXN "
                "conforme al Artículo 1995 del Código Civil del Estado de Jalisco."
            ),
            citation_ids=["ccjal-1995-vii"],
            evidence_ids=["ev-1"],
        )
    ]
    out = reviewer(state)  # type: ignore[arg-type]
    assert out["review"].approved is True
    assert out["review"].issues == []


def test_revisor_rechaza_cita_inventada_en_ids_y_en_texto() -> None:
    state = _base_valid_state()
    state["drafts"] = [
        Draft(
            name="carta_requerimiento",
            kind="carta_requerimiento",
            title="Carta de requerimiento",
            body="Según el Artículo 9999 debe pagar $12,000.00.",
            citation_ids=["ccjal-9999"],
            evidence_ids=["ev-1"],
        )
    ]
    out = reviewer(state)  # type: ignore[arg-type]
    assert out["review"].approved is False
    messages = " ".join(i.message for i in out["review"].issues)
    assert "ccjal-9999" in messages
    assert "9999" in messages


def test_revisor_rechaza_monto_inconsistente_y_hecho_sin_evidencia() -> None:
    state = _base_valid_state()
    state["timeline"] = [
        TimelineEvent(
            date=date(2026, 10, 1),
            description="Hecho sin respaldo",
            evidence_ids=[],
        )
    ]
    state["drafts"] = [
        Draft(
            name="carta_requerimiento",
            kind="carta_requerimiento",
            title="Carta",
            body="Solicito el pago de $99,000.00 conforme al Artículo 1995.",
            citation_ids=["ccjal-1995-vii"],
            evidence_ids=["ev-1"],
        )
    ]
    out = reviewer(state)  # type: ignore[arg-type]
    assert out["review"].approved is False
    messages = " ".join(i.message for i in out["review"].issues)
    assert "evidence_ids" in messages
    assert "99,000.00" in messages
