import datetime as dt
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel

Kind = Literal[
    "carta_requerimiento",
    "requerimiento_pago",
    "mensaje",
    "reclamo_proveedor",
    "queja_profeco",
    "cronologia",
]


class Fact(BaseModel):
    id: str
    file: str
    page: int | None = None
    quote: str
    text: str
    date: dt.date | None = None
    amount: Decimal | None = None
    # False cuando la cita salió de una imagen y no se pudo comprobar contra texto.
    verified: bool = True


class Event(BaseModel):
    date: dt.date
    text: str
    amount: Decimal | None = None
    evidence_ids: list[str]
    verified: bool = True


class Annex(BaseModel):
    num: int
    file: str


class Draft(BaseModel):
    kind: Kind
    title: str
    body: str
    fmt: Literal["html", "text"] = "html"


class Deliverable(BaseModel):
    name: str
    kind: Kind
    path: str
