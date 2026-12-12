from typing import TypeVar

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage
from pydantic import BaseModel, ValidationError

T = TypeVar("T", bound=BaseModel)


def _text(msg: BaseMessage) -> str:
    if isinstance(msg.content, str):
        return msg.content
    parts = [p.get("text", "") for p in msg.content if isinstance(p, dict)]
    return "".join(str(p) for p in parts)


def _clean(s: str) -> str:
    s = s.strip()
    if s.startswith("```"):
        s = s.split("\n", 1)[1] if "\n" in s else ""
        s = s.rsplit("```", 1)[0]
    return s.strip()


def ask(llm: BaseChatModel, msgs: list[BaseMessage], model: type[T]) -> T:
    out = _text(llm.invoke(msgs))
    try:
        return model.model_validate_json(_clean(out))
    except ValidationError as e:
        retry = [
            *msgs,
            AIMessage(content=out),
            HumanMessage(
                content=f"Tu respuesta no es JSON válido para el esquema: {e}. "
                "Responde solo con el JSON corregido."
            ),
        ]
        return model.model_validate_json(_clean(_text(llm.invoke(retry))))
