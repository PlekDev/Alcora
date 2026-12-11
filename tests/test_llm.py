from collections.abc import Iterator

import pytest
from langchain_core.language_models import FakeListChatModel
from langchain_core.messages import HumanMessage
from pydantic import BaseModel, ValidationError

from alcora.llm import set_chat_model, structured_call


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
