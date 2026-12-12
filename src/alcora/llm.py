"""Acceso al LLM.

Los agentes no crean modelos por su cuenta. Usan:
- `try_structured_call()`: devuelve `None` si no hay LLM o si falla. **El agente debe tener
  una ruta en Python para ese caso** (modo sin LLM), así la demo nunca se cae por el modelo.
- `structured_call()`: igual, pero lanza la excepción.

Modo sin LLM: `LLM_ENABLED=false`, o automático si no hay llave del proveedor en `.env`.
En pruebas se inyecta un modelo falso con `set_chat_model()`.
"""

from __future__ import annotations

import logging
from collections.abc import Sequence
from functools import cache
from pathlib import Path
from typing import Any, TypeVar

from langchain.chat_models import init_chat_model
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AnyMessage, BaseMessage, HumanMessage
from pydantic import BaseModel, ValidationError

from alcora.config import get_settings

log = logging.getLogger(__name__)

T = TypeVar("T", bound=BaseModel)

_override: BaseChatModel | None = None

# Nombres cortos que se aceptan en LLM_PROVIDER → nombre que espera LangChain.
PROVIDER_ALIASES = {"google": "google_genai", "gemini": "google_genai"}

PROMPTS_DIR = Path(__file__).parent / "prompts"


@cache
def load_prompt(agent: str) -> str:
    """Lee `src/alcora/prompts/<agent>.md`."""
    return (PROMPTS_DIR / f"{agent}.md").read_text(encoding="utf-8")


def set_chat_model(model: BaseChatModel | None) -> None:
    """Reemplaza el modelo (para pruebas con `FakeListChatModel`). `None` restaura el real."""
    global _override
    _override = model


def llm_available() -> bool:
    """¿Hay un LLM que usar? Con un modelo inyectado (pruebas) siempre es sí."""
    return _override is not None or get_settings().llm_active


def describe_mode() -> str:
    """Texto corto para logs y para `GET /salud`."""
    if _override is not None:
        return "falso"
    s = get_settings()
    return f"{s.llm_provider}:{s.llm_model}" if s.llm_active else "sin_llm"


class LLMUnavailable(RuntimeError):
    pass


@cache
def _real_model() -> BaseChatModel:
    s = get_settings()
    key = s.llm_api_key
    kwargs: dict[str, Any] = {"temperature": s.llm_temperature, "timeout": s.llm_timeout_s}
    if key:
        kwargs["api_key"] = key.get_secret_value()
    provider = PROVIDER_ALIASES.get(s.llm_provider, s.llm_provider)
    model: BaseChatModel = init_chat_model(s.llm_model, model_provider=provider, **kwargs)
    return model


def get_chat_model() -> BaseChatModel:
    if _override is not None:
        return _override
    if not get_settings().llm_active:
        raise LLMUnavailable("Modo sin LLM: falta la llave del proveedor o LLM_ENABLED=false")
    return _real_model()


def message_text(message: BaseMessage) -> str:
    """Texto de una respuesta. Gemini y otros devuelven una lista de partes, no un `str`."""
    if isinstance(message.content, str):
        return message.content
    parts = [
        p if isinstance(p, str) else str(p.get("text", ""))
        for p in message.content
        if isinstance(p, str) or (isinstance(p, dict) and p.get("type", "text") == "text")
    ]
    return "".join(parts)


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
        content = message_text(reply)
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


def try_structured_call(schema: type[T], messages: Sequence[AnyMessage]) -> T | None:
    """Como `structured_call`, pero devuelve `None` si no hay LLM o si falla por cualquier causa.

    Uso en un agente:

        result = try_structured_call(Modelo, mensajes)
        if result is None:
            result = ruta_en_python(state)
    """
    if not llm_available():
        return None
    try:
        return structured_call(schema, messages)
    except Exception as exc:
        log.warning("LLM falló (%s: %s); se usa la ruta sin LLM", type(exc).__name__, exc)
        return None
