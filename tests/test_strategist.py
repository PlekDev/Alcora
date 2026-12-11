import json
from datetime import date
from decimal import Decimal

from langchain_core.language_models import FakeListChatModel

from alcora.agents.strategist import compute_deadlines, strategist
from alcora.llm import set_chat_model
from alcora.models.schemas import CaseFacts, UserApproval
from alcora.rag import get_fragment_map


def test_estratega_renta_incluye_ija_y_entregables() -> None:
    fmap = get_fragment_map()
    set_chat_model(
        FakeListChatModel(
            responses=[
                json.dumps(
                    {
                        "summary": (
                            "Solicitar el depósito por escrito y acudir al IJA si no responde."
                        ),
                        "steps": [
                            "Enviar carta de requerimiento",
                            "Acudir a conciliación al IJA",
                        ],
                        "risks": ["El arrendador puede alegar daños"],
                    }
                )
            ]
        )
    )
    out = strategist(
        {
            "case_type": "renta",
            "case_facts": CaseFacts(
                summary="No me devuelven el depósito",
                state="Jalisco",
                city="Guadalajara",
                amount_mxn=Decimal("12000"),
            ),
            "legal_basis": [fmap["ccjal-1995-vii"].to_citation()],
        }
    )
    strat = out["strategy"]
    assert strat.amount_claimed_mxn == Decimal("12000")
    assert strat.deliverables == ["carta_requerimiento", "cronologia", "mensaje_corto"]
    assert len(strat.deadlines) == 2
    assert strat.deadlines[0].due_date is not None
    assert "Alcora es una herramienta de autogestión" in " ".join(strat.risks)


def test_estratega_consumidor_calcula_plazos_en_python() -> None:
    fmap = get_fragment_map()
    deadlines = compute_deadlines(
        "consumidor",
        CaseFacts(start_date=date(2026, 2, 1)),
        [fmap["lfpc-93"].to_citation(), fmap["lfpc-105"].to_citation()],
        reference_date=date(2026, 10, 1),
    )
    assert deadlines[0].due_date == date(2026, 10, 16)
    assert deadlines[0].citation_id == "lfpc-93"
    assert deadlines[1].due_date == date(2027, 2, 1)
    assert deadlines[1].citation_id == "lfpc-105"


def test_estratega_ajusta_tras_rechazo_del_usuario() -> None:
    set_chat_model(
        FakeListChatModel(
            responses=[
                json.dumps(
                    {
                        "summary": "Ruta ajustada incluyendo los comentarios del usuario.",
                        "steps": ["Enviar reclamo con bonificación del 20%", "Queja Profeco"],
                        "risks": ["Requiere comprobante de compra"],
                    }
                )
            ]
        )
    )
    out = strategist(
        {
            "case_type": "consumidor",
            "case_facts": CaseFacts(
                summary="Producto defectuoso",
                amount_mxn=Decimal("5000"),
                start_date=date(2026, 9, 1),
            ),
            "user_approval": UserApproval(
                approved=False,
                comments="Agrega la solicitud de bonificación del 20%",
            ),
        }
    )
    strat = out["strategy"]
    assert strat.deliverables == ["reclamo_proveedor", "queja_profeco", "cronologia"]
    assert "bonificación" in strat.steps[0].lower()
