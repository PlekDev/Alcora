"""Acceso al LLM.

Los agentes no crean modelos por su cuenta: usan `get_chat_model()` y
`structured_call()`. En pruebas se inyecta un modelo falso con `set_chat_model()`.
"""

from __future__ import annotations

from collections.abc import Sequence
from functools import cache
from pathlib import Path
from typing import TypeVar

from langchain.chat_models import init_chat_model
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AnyMessage, HumanMessage
from pydantic import BaseModel, ValidationError

from alcora.config import get_settings

T = TypeVar("T", bound=BaseModel)

_override: BaseChatModel | None = None

PROMPTS_DIR = Path(__file__).parent / "prompts"


@cache
def load_prompt(agent: str) -> str:
    """Lee `src/alcora/prompts/<agent>.md`."""
    return (PROMPTS_DIR / f"{agent}.md").read_text(encoding="utf-8")


def set_chat_model(model: BaseChatModel | None) -> None:
    """Reemplaza el modelo (para pruebas con `FakeListChatModel`). `None` restaura el real."""
    global _override
    _override = model


def get_chat_model() -> BaseChatModel:
    if _override is not None:
        return _override
    s = get_settings()
    return init_chat_model(
        s.llm_model, model_provider=s.llm_provider, temperature=s.llm_temperature
    )


def _extract_json(text: str) -> str:
    """Quita cercas de código Markdown si el modelo las agregó."""
    text = text.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[1] if "\n" in text else ""
        text = text.rsplit("```", 1)[0]
    return text.strip()


def structured_call(schema: type[T], messages: Sequence[AnyMessage]) -> T:
    """Pide al LLM un JSON que cumpla `schema`. Valida con Pydantic y reintenta una vez.

    Funciona con cualquier modelo (incluido el falso): pide JSON en texto y lo valida,
    en lugar de depender de `with_structured_output` del proveedor.
    """
    model = get_chat_model()
    history: list[AnyMessage] = list(messages)
    retries = get_settings().llm_max_retries
    last_error: ValidationError | None = None

    for _ in range(retries + 1):
        reply = model.invoke(history)
        content = reply.content if isinstance(reply.content, str) else str(reply.content)
        try:
            return schema.model_validate_json(_extract_json(content))
        except ValidationError as exc:
            last_error = exc
            history = [
                *history,
                reply,
                HumanMessage(
                    content=(
                        "Tu respuesta no es un JSON válido para el esquema. "
                        f"Errores: {exc.errors(include_url=False)}. "
                        "Responde solo con el JSON corregido."
                    )
                ),
            ]

    assert last_error is not None
    raise last_error
