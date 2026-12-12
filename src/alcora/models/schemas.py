"""Contrato de datos de Alcora.

Solo Persona 1 modifica este archivo. Si necesitas un campo, pídelo en `estado/`.

Convenciones:
- Los montos van en pesos mexicanos como `Decimal` (nunca `float`).
- Las fechas son `date` (sin hora) salvo que se indique otra cosa.
- Todo hecho lleva `evidence_ids` que apuntan a `Evidence.id`.
- Toda cita legal lleva `citation_id` que apunta a un fragmento de `data/legal/`.
"""

from __future__ import annotations

import datetime as dt
import operator
from datetime import date
from decimal import Decimal
from typing import Annotated, Literal, TypedDict

from langchain_core.messages import AnyMessage
from langgraph.graph.message import add_messages
from pydantic import BaseModel, Field

CaseType = Literal["renta", "consumidor", "servicios", "fuera_de_alcance"]

AgentName = Literal[
    "entrevistador",
    "clasificador",
    "derivacion",
    "analista_evidencia",
    "investigador_legal",
    "estratega",
    "aprobacion",
    "redactor",
    "revisor",
    "entrega",
]

EventStatus = Literal["en_curso", "listo", "error"]

DraftKind = Literal[
    "carta_requerimiento",  # renta: carta al arrendador
    "requerimiento_pago",  # servicios: carta de cobro al contratador/cliente
    "mensaje_corto",  # renta y servicios: WhatsApp o correo
    "reclamo_proveedor",  # consumidor: reclamo directo al proveedor
    "queja_profeco",  # consumidor: borrador de queja para Profeco
    "cronologia",  # todos: cronología con anexos
]


class _Model(BaseModel):
    model_config = {"extra": "forbid"}


# ---------------------------------------------------------------------------
# Entrada del usuario
# ---------------------------------------------------------------------------


class UploadedFile(_Model):
    """Archivo que subió el usuario. Lo crea la API."""

    id: str
    filename: str
    path: str
    content_type: str
    size_bytes: int


class CaseFacts(_Model):
    """Datos mínimos del caso. Los llena el entrevistador."""

    summary: str = ""
    state: str | None = None  # entidad federativa, p. ej. "Jalisco"
    city: str | None = None
    counterparty: str | None = None  # arrendador o proveedor
    amount_mxn: Decimal | None = None  # monto en disputa
    start_date: date | None = None  # inicio del contrato o fecha de compra
    end_date: date | None = None  # fin del contrato o fecha del incumplimiento
    extra: dict[str, str] = Field(default_factory=dict)  # datos propios de cada tipo de caso


# ---------------------------------------------------------------------------
# Evidencia y cronología
# ---------------------------------------------------------------------------


class Evidence(_Model):
    """Fragmento de un archivo que respalda un hecho."""

    id: str  # p. ej. "ev-1"
    file_id: str
    filename: str
    page: int | None = None  # None en imágenes
    quote: str  # texto literal o descripción de lo que se ve
    annex_number: int | None = None  # número de anexo en el PDF final
    text: str = ""  # el hecho en palabras del analista
    date: dt.date | None = None  # sacada de la cita en Python
    amount_mxn: Decimal | None = None  # sacado de la cita en Python
    # False si salió de una imagen y no se pudo confirmar (se marca "POR CONFIRMAR")
    verified: bool = True


class TimelineEvent(_Model):
    """Hecho fechado de la cronología."""

    date: date
    description: str
    amount_mxn: Decimal | None = None
    evidence_ids: list[str] = Field(default_factory=list)
    verified: bool = True  # False si algún hecho viene de una imagen sin confirmar


# ---------------------------------------------------------------------------
# Base legal y estrategia
# ---------------------------------------------------------------------------


class LegalCitation(_Model):
    """Fragmento literal de la base legal verificada (`data/legal/`)."""

    citation_id: str  # id del fragmento en data/legal/
    law: str  # p. ej. "Código Civil del Estado de Jalisco"
    article: str  # p. ej. "Artículo 2000"
    text: str  # texto literal
    source_url: str
    consulted_on: date
    relevance: str = ""  # por qué aplica a este caso


class Deadline(_Model):
    description: str
    due_date: date | None = None  # calculada en Python
    citation_id: str | None = None


class Strategy(_Model):
    """Ruta propuesta. El usuario la aprueba antes de redactar."""

    summary: str
    steps: list[str]  # p. ej. ["carta de requerimiento", "conciliación IJA", "vía civil"]
    amount_claimed_mxn: Decimal | None = None
    deadlines: list[Deadline] = Field(default_factory=list)
    risks: list[str] = Field(default_factory=list)
    deliverables: list[DraftKind] = Field(default_factory=list)


class UserApproval(_Model):
    """Respuesta del usuario a la estrategia (valor con el que se reanuda el interrupt)."""

    approved: bool
    comments: str = ""


# ---------------------------------------------------------------------------
# Redacción, revisión y entrega
# ---------------------------------------------------------------------------


class Draft(_Model):
    name: str  # identificador único, p. ej. "carta_requerimiento"
    kind: DraftKind
    title: str
    body: str  # HTML (o texto plano si fmt="text") ya renderizado
    fmt: Literal["html", "text"] = "html"
    citation_ids: list[str] = Field(default_factory=list)
    evidence_ids: list[str] = Field(default_factory=list)


class ReviewIssue(_Model):
    draft_name: str
    severity: Literal["error", "aviso"]
    message: str


class Review(_Model):
    approved: bool
    issues: list[ReviewIssue] = Field(default_factory=list)


class Deliverable(_Model):
    name: str  # se usa en GET /casos/{id}/entregables/{name}
    filename: str
    path: str
    content_type: str = "application/pdf"


# ---------------------------------------------------------------------------
# Traza y eventos
# ---------------------------------------------------------------------------


class TraceEntry(_Model):
    """Una ejecución de un agente. La agrega el grafo, no los agentes."""

    agent: AgentName
    status: EventStatus
    ms: int
    message: str = ""


class AgentEvent(_Model):
    """Evento SSE. Contrato P1 ↔ P4: no cambiar los nombres de los campos."""

    agente: AgentName
    estado: EventStatus
    mensaje: str = ""
    ms: int = 0


# ---------------------------------------------------------------------------
# Estado del grafo
# ---------------------------------------------------------------------------


class AlcoraState(TypedDict, total=False):
    """Estado compartido del grafo.

    Cada nodo recibe el estado completo y devuelve **solo** las llaves que cambia.
    Las llaves con reductor (`messages`, `files`, `trace`) se acumulan; el resto se reemplaza.
    """

    case_id: str
    messages: Annotated[list[AnyMessage], add_messages]
    files: Annotated[list[UploadedFile], operator.add]

    case_facts: CaseFacts
    missing_info: list[str]
    case_type: CaseType
    referral: str  # mensaje de derivación cuando el caso está fuera de alcance

    evidence: list[Evidence]
    timeline: list[TimelineEvent]
    legal_basis: list[LegalCitation]
    strategy: Strategy
    user_approval: UserApproval

    drafts: list[Draft]
    review: Review
    deliverables: list[Deliverable]

    trace: Annotated[list[TraceEntry], operator.add]
