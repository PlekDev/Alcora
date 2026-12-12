from collections.abc import Iterator

import pytest
from langchain_core.language_models import FakeListChatModel
from langchain_core.messages import HumanMessage
from pydantic import BaseModel, ValidationError

from alcora.config import Settings
from alcora.llm import describe_mode, set_chat_model, structured_call, try_structured_call


class Monto(BaseModel):
    monto: int


@pytest.fixture(autouse=True)
def _restaura_modelo() -> Iterator[None]:
    yield
    set_chat_model(None)


def test_valida_json_con_cercas() -> None:
    set_chat_model(FakeListChatModel(responses=['```json\n{"monto": 12000}\n```']))
    assert structured_call(Monto, [HumanMessage(content="x")]).monto == 12000


def test_reintenta_una_vez() -> None:
    set_chat_model(FakeListChatModel(responses=["no es json", '{"monto": 5}']))
    assert structured_call(Monto, [HumanMessage(content="x")]).monto == 5


def test_falla_tras_el_reintento() -> None:
    set_chat_model(FakeListChatModel(responses=["malo", "malo otra vez"]))
    with pytest.raises(ValidationError):
        structured_call(Monto, [HumanMessage(content="x")])


def test_modo_sin_llm_devuelve_none() -> None:
    set_chat_model(None)
    assert describe_mode() == "sin_llm"
    assert try_structured_call(Monto, [HumanMessage(content="x")]) is None


def test_try_devuelve_none_si_falla() -> None:
    set_chat_model(FakeListChatModel(responses=["malo", "malo"]))
    assert try_structured_call(Monto, [HumanMessage(content="x")]) is None


def test_modo_automatico_segun_llave(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("LLM_ENABLED")
    sin_llave = Settings(_env_file=None, llm_provider="anthropic")
    assert not sin_llave.llm_active
    con_llave = Settings(_env_file=None, llm_provider="anthropic", anthropic_api_key="sk-x")
    assert con_llave.llm_active
    forzado = Settings(_env_file=None, anthropic_api_key="sk-x", llm_enabled=False)
    assert not forzado.llm_active


def test_texto_de_respuesta_en_partes() -> None:
    from langchain_core.messages import AIMessage

    from alcora.llm import message_text

    parts = AIMessage(
        content=[{"type": "text", "text": '{"monto": '}, {"type": "text", "text": "7}"}]
    )
    assert message_text(parts) == '{"monto": 7}'
