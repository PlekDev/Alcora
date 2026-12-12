"""Lógica de casos: corre el grafo en segundo plano y publica eventos."""

from __future__ import annotations

import asyncio
import shutil
import uuid
from pathlib import Path
from typing import Any, Literal, cast

from langchain_core.messages import HumanMessage
from langchain_core.runnables import RunnableConfig
from langgraph.graph.state import CompiledStateGraph
from langgraph.types import Command

from alcora.api.events import EventBus
from alcora.config import Settings
from alcora.models.schemas import AlcoraState, UploadedFile

CaseStatus = Literal[
    "entrevista", "procesando", "esperando_aprobacion", "terminado", "derivado", "error"
]


class CaseNotFound(Exception):
    pass


class CaseBusy(Exception):
    pass


class CaseService:
    def __init__(self, graph: CompiledStateGraph[AlcoraState], settings: Settings) -> None:
        self.graph = graph
        self.settings = settings
        self.bus = EventBus()
        self._running: set[str] = set()
        self._errors: dict[str, str] = {}
        self._tasks: set[asyncio.Task[None]] = set()

    # -- utilidades ---------------------------------------------------------

    @staticmethod
    def config(case_id: str) -> RunnableConfig:
        return {"configurable": {"thread_id": case_id}}

    def values(self, case_id: str) -> dict[str, Any]:
        snapshot = self.graph.get_state(self.config(case_id))
        if not snapshot.values:
            raise CaseNotFound(case_id)
        return dict(snapshot.values)

    def status(self, case_id: str) -> CaseStatus:
        if case_id in self._running:
            return "procesando"
        if case_id in self._errors:
            return "error"
        snapshot = self.graph.get_state(self.config(case_id))
        if not snapshot.values:
            raise CaseNotFound(case_id)
        if "aprobacion" in snapshot.next:
            return "esperando_aprobacion"
        if snapshot.values.get("deliverables"):
            return "terminado"
        if snapshot.values.get("referral"):
            return "derivado"
        return "entrevista"

    def _require(self, case_id: str, allowed: set[CaseStatus]) -> None:
        current = self.status(case_id)
        if current not in allowed:
            raise CaseBusy(f"El caso está en estado '{current}'")

    # -- operaciones --------------------------------------------------------

    def create(self) -> str:
        case_id = uuid.uuid4().hex[:12]
        self.graph.update_state(self.config(case_id), {"case_id": case_id}, as_node="__start__")
        return case_id

    def add_file(self, case_id: str, filename: str, content_type: str, data: bytes) -> UploadedFile:
        self._require(case_id, {"entrevista", "error"})
        file_id = uuid.uuid4().hex[:8]
        safe_name = Path(filename).name or "archivo"
        # Una carpeta por archivo: así se conserva el nombre original (se ve en los anexos).
        folder = self.settings.uploads_dir / case_id / file_id
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / safe_name
        path.write_bytes(data)
        uploaded = UploadedFile(
            id=file_id,
            filename=safe_name,
            path=str(path),
            content_type=content_type,
            size_bytes=len(data),
        )
        self.graph.update_state(self.config(case_id), {"files": [uploaded]}, as_node="__start__")
        return uploaded

    def send_message(self, case_id: str, text: str) -> None:
        self._require(case_id, {"entrevista", "error", "terminado", "derivado"})
        self._start(case_id, {"case_id": case_id, "messages": [HumanMessage(content=text)]})

    def approve(self, case_id: str, approved: bool, comments: str) -> None:
        self._require(case_id, {"esperando_aprobacion"})
        self._start(case_id, Command(resume={"approved": approved, "comments": comments}))

    def close(self, case_id: str) -> None:
        """Borra los archivos subidos y los entregables del caso."""
        self.status(case_id)  # valida que exista
        for folder in (self.settings.uploads_dir / case_id, self.settings.output_dir / case_id):
            shutil.rmtree(folder, ignore_errors=True)
        self.graph.checkpointer.delete_thread(case_id)  # type: ignore[union-attr]
        self.bus.clear(case_id)

    # -- ejecución en segundo plano -----------------------------------------

    def _start(self, case_id: str, graph_input: Any) -> None:
        self._running.add(case_id)
        self._errors.pop(case_id, None)
        task = asyncio.create_task(self._run(case_id, graph_input))
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    async def _run(self, case_id: str, graph_input: Any) -> None:
        loop = asyncio.get_running_loop()

        def publish(kind: str, data: dict[str, Any]) -> None:
            loop.call_soon_threadsafe(self.bus.publish, case_id, kind, data)

        def work() -> None:
            for mode, chunk in self.graph.stream(
                graph_input, self.config(case_id), stream_mode=["custom", "updates"]
            ):
                if mode == "custom":
                    publish("agente", cast(dict[str, Any], chunk))

        try:
            await asyncio.to_thread(work)
        except Exception as exc:  # el error ya se publicó como evento del agente
            self._errors[case_id] = str(exc)
        finally:
            self._running.discard(case_id)
            await asyncio.sleep(0)  # deja pasar los últimos eventos del hilo
            self.bus.publish(case_id, "estado", {"estado": self.status(case_id)})
