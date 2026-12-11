"""Bus de eventos en memoria por caso, para el SSE."""

from __future__ import annotations

import asyncio
from collections import defaultdict
from collections.abc import AsyncIterator
from typing import Any


class EventBus:
    """Guarda el historial de eventos de cada caso y despierta a los suscriptores."""

    def __init__(self) -> None:
        self._history: dict[str, list[tuple[str, dict[str, Any]]]] = defaultdict(list)
        self._signals: dict[str, asyncio.Event] = defaultdict(asyncio.Event)

    def publish(self, case_id: str, kind: str, data: dict[str, Any]) -> None:
        """Debe llamarse desde el hilo del event loop."""
        self._history[case_id].append((kind, data))
        signal = self._signals[case_id]
        signal.set()
        self._signals[case_id] = asyncio.Event()

    async def subscribe(self, case_id: str) -> AsyncIterator[tuple[str, dict[str, Any]]]:
        """Reproduce el historial y luego espera eventos nuevos."""
        sent = 0
        while True:
            history = self._history[case_id]
            while sent < len(history):
                yield history[sent]
                sent += 1
            await self._signals[case_id].wait()

    def clear(self, case_id: str) -> None:
        self._history.pop(case_id, None)
        self._signals.pop(case_id, None)
