"""API de Alcora (FastAPI + SSE). Documentación en /docs."""

from __future__ import annotations

import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Any

from fastapi import Depends, FastAPI, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sse_starlette.sse import EventSourceResponse

from alcora.api.service import CaseBusy, CaseNotFound, CaseService, CaseStatus
from alcora.config import Settings, get_settings
from alcora.graph import compile_graph, sqlite_checkpointer
from alcora.models.schemas import UploadedFile

# -- modelos de la API ------------------------------------------------------


class NewCase(BaseModel):
    case_id: str


class MessageIn(BaseModel):
    texto: str


class ApprovalIn(BaseModel):
    aprobado: bool
    comentarios: str = ""


class Accepted(BaseModel):
    estado: CaseStatus


class CaseView(BaseModel):
    case_id: str
    estado: CaseStatus
    mensajes: list[dict[str, str]]
    datos: dict[str, Any]


# -- aplicación -------------------------------------------------------------


def get_service(request: Request) -> CaseService:
    service: CaseService = request.app.state.service
    return service


Svc = Annotated[CaseService, Depends(get_service)]


def create_app(service: CaseService | None = None, settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        if service is None:
            graph = compile_graph(sqlite_checkpointer(settings.checkpoint_db))
            app.state.service = CaseService(graph, settings)
        else:
            app.state.service = service
        yield

    app = FastAPI(title="Alcora", version="0.1.0", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    def guard(case_id: str, service: CaseService) -> None:
        try:
            service.status(case_id)
        except CaseNotFound as exc:
            raise HTTPException(404, "Caso no encontrado") from exc

    @app.post("/casos", status_code=201)
    def create_case(service: Svc) -> NewCase:
        return NewCase(case_id=service.create())

    @app.post("/casos/{case_id}/mensajes", status_code=202)
    async def send_message(case_id: str, body: MessageIn, service: Svc) -> Accepted:
        guard(case_id, service)
        try:
            service.send_message(case_id, body.texto)
        except CaseBusy as exc:
            raise HTTPException(409, str(exc)) from exc
        return Accepted(estado=service.status(case_id))

    @app.post("/casos/{case_id}/archivos", status_code=201)
    async def upload(case_id: str, archivo: UploadFile, service: Svc) -> UploadedFile:
        guard(case_id, service)
        content_type = archivo.content_type or ""
        if content_type not in settings.allowed_content_type_set:
            raise HTTPException(415, f"Tipo de archivo no permitido: {content_type}")
        limit = settings.max_upload_mb * 1024 * 1024
        data = await archivo.read(limit + 1)
        if len(data) > limit:
            raise HTTPException(413, f"El archivo supera {settings.max_upload_mb} MB")
        try:
            return service.add_file(case_id, archivo.filename or "archivo", content_type, data)
        except CaseBusy as exc:
            raise HTTPException(409, str(exc)) from exc

    @app.post("/casos/{case_id}/aprobacion", status_code=202)
    async def approve(case_id: str, body: ApprovalIn, service: Svc) -> Accepted:
        guard(case_id, service)
        try:
            service.approve(case_id, body.aprobado, body.comentarios)
        except CaseBusy as exc:
            raise HTTPException(409, str(exc)) from exc
        return Accepted(estado=service.status(case_id))

    @app.get("/casos/{case_id}")
    def get_case(case_id: str, service: Svc) -> CaseView:
        guard(case_id, service)
        values = service.values(case_id)
        messages = [
            {"rol": "usuario" if m.type == "human" else "alcora", "texto": str(m.content)}
            for m in values.get("messages", [])
        ]
        datos = {
            k: (
                [x.model_dump(mode="json") for x in v]
                if isinstance(v, list)
                else v.model_dump(mode="json")
                if isinstance(v, BaseModel)
                else v
            )
            for k, v in values.items()
            if k not in ("messages", "case_id")
        }
        return CaseView(
            case_id=case_id, estado=service.status(case_id), mensajes=messages, datos=datos
        )

    @app.get("/casos/{case_id}/eventos")
    async def events(case_id: str, service: Svc) -> EventSourceResponse:
        guard(case_id, service)

        async def stream() -> AsyncIterator[dict[str, str]]:
            async for kind, data in service.bus.subscribe(case_id):
                yield {"event": kind, "data": json.dumps(data, ensure_ascii=False)}

        return EventSourceResponse(stream())

    @app.get("/casos/{case_id}/entregables/{name}")
    def deliverable(case_id: str, name: str, service: Svc) -> FileResponse:
        guard(case_id, service)
        for d in service.values(case_id).get("deliverables", []):
            if d.name == name and Path(d.path).is_file():
                return FileResponse(d.path, media_type=d.content_type, filename=d.filename)
        raise HTTPException(404, "Entregable no encontrado")

    @app.delete("/casos/{case_id}", status_code=204)
    def close_case(case_id: str, service: Svc) -> None:
        guard(case_id, service)
        try:
            service.close(case_id)
        except CaseBusy as exc:
            raise HTTPException(409, str(exc)) from exc

    return app


app = create_app()
