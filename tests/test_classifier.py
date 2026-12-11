import pytest
from langchain_core.language_models import FakeListChatModel

from alcora.agents.classifier import classify_keywords, classify_text
from alcora.demo import CASES, DemoCase
from alcora.llm import set_chat_model


@pytest.mark.parametrize("case", CASES, ids=lambda c: c.id)
def test_casos_demo(case: DemoCase) -> None:
    assert classify_text(" ".join(case.messages)) == case.expected_type


@pytest.mark.parametrize(
    ("texto", "esperado"),
    [
        ("El casero no me devuelve el depósito", "renta"),
        ("Me llegó un producto defectuoso y no respetan la garantía", "consumidor"),
        ("Me cobraron dos veces en la tienda", "consumidor"),
        ("Quiero el divorcio", "fuera_de_alcance"),
    ],
)
def test_palabras_clave(texto: str, esperado: str) -> None:
    assert classify_keywords(texto) == esperado


def test_sin_senal_clara_y_sin_llm_deriva() -> None:
    assert classify_keywords("Hola") is None
    assert classify_text("Hola", use_llm=False) == "fuera_de_alcance"


def test_sin_senal_clara_decide_el_llm() -> None:
    set_chat_model(FakeListChatModel(responses=['{"case_type": "renta", "reason": "x"}']))
    assert classify_text("Tengo un problema con el lugar donde vivía", use_llm=True) == "renta"


def test_fuera_de_alcance_no_consulta_al_llm() -> None:
    set_chat_model(FakeListChatModel(responses=['{"case_type": "renta"}']))
    assert classify_text("Me despidieron y no me depositan", use_llm=True) == "fuera_de_alcance"


def test_si_el_llm_falla_deriva() -> None:
    set_chat_model(FakeListChatModel(responses=["basura", "más basura"]))
    assert classify_text("Algo raro me pasó", use_llm=True) == "fuera_de_alcance"
