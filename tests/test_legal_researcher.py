import json
from decimal import Decimal

from langchain_core.language_models import FakeListChatModel

from alcora.agents.legal_researcher import legal_researcher
from alcora.llm import set_chat_model
from alcora.models.schemas import CaseFacts
from alcora.rag import get_fragment_map


def test_investigador_ignora_citas_inventadas_del_llm() -> None:
    llm_reply = json.dumps(
        {
            "selected": [
                {"citation_id": "ccjal-9999-falsa", "relevance": "Inventada"},
                {"citation_id": "ccjal-1995-vii", "relevance": "Obliga a devolver el saldo."},
            ]
        }
    )
    set_chat_model(FakeListChatModel(responses=[llm_reply]))

    out = legal_researcher(
        {
            "case_type": "renta",
            "case_facts": CaseFacts(
                summary="El arrendador no devuelve el depósito al terminar el contrato.",
                state="Jalisco",
                city="Guadalajara",
                amount_mxn=Decimal("12000"),
            ),
        }
    )
    corpus = get_fragment_map()
    citations = out["legal_basis"]
    assert len(citations) == 1
    assert citations[0].citation_id == "ccjal-1995-vii"
    assert citations[0].text == corpus["ccjal-1995-vii"].text
    assert citations[0].source_url == corpus["ccjal-1995-vii"].source_url


def test_investigador_fallback_si_llm_falla() -> None:
    set_chat_model(FakeListChatModel(responses=["no es json", "tampoco"]))
    out = legal_researcher(
        {
            "case_type": "consumidor",
            "case_facts": CaseFacts(
                summary="Compré una lavadora en línea y nunca llegó; quiero reembolso.",
                amount_mxn=Decimal("8500"),
            ),
        }
    )
    corpus = get_fragment_map()
    citations = out["legal_basis"]
    assert len(citations) >= 2
    assert all(c.citation_id in corpus for c in citations)
    assert all(c.text == corpus[c.citation_id].text for c in citations)


def test_investigador_fuera_de_alcance_devuelve_vacio() -> None:
    out = legal_researcher({"case_type": "fuera_de_alcance"})
    assert out == {"legal_basis": []}
