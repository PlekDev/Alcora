import datetime as dt
import hashlib
import re
from collections.abc import Callable, Mapping
from decimal import Decimal
from operator import itemgetter
from pathlib import Path
from typing import Any

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel, ValidationError

from alcora.documents import timeline
from alcora.documents.llmjson import ask
from alcora.documents.models import Draft, Event, Fact, Kind
from alcora.documents.parse import amounts, dates, fmt_date, fmt_money, in_words
from alcora.documents.render import render

PROMPT = Path(__file__).parents[1] / "prompts" / "drafter.md"
LAW = re.compile(
    r"\bart[íi]culo|\bart\.|\bc[óo]digo\s+(?:civil|penal|federal|de\s+comercio)|\bley\b",
    re.IGNORECASE,
)
UNCONFIRMED = "[POR CONFIRMAR]"
ANNEX = re.compile(r"\bAnexo\s+(\d+)", re.IGNORECASE)

DOCS: dict[str, list[tuple[Kind, str, str]]] = {
    "renta": [
        ("carta_requerimiento", "Carta de requerimiento", "carta_requerimiento.html"),
        ("mensaje", "Mensaje corto", "mensaje.txt"),
        ("cronologia", "Cronología de hechos", "cronologia.html"),
    ],
    "consumidor": [
        ("reclamo_proveedor", "Reclamo al proveedor", "reclamo_proveedor.html"),
        ("queja_profeco", "Borrador de queja ante Profeco", "queja_profeco.html"),
        ("cronologia", "Cronología de hechos", "cronologia.html"),
    ],
    "servicios": [
        ("requerimiento_pago", "Carta de requerimiento de pago", "requerimiento_pago.html"),
        ("mensaje", "Mensaje corto", "mensaje_servicios.txt"),
        ("cronologia", "Cronología de hechos", "cronologia.html"),
    ],
}

LABELS = {
    "nombre": "NOMBRE COMPLETO",
    "contraparte": "NOMBRE DEL ARRENDADOR",
    "domicilio": "DOMICILIO DEL INMUEBLE",
    "ciudad": "CIUDAD",
    "correo": "CORREO",
    "telefono": "TELÉFONO",
    "fecha_salida": "FECHA DE ENTREGA DEL INMUEBLE",
    "fecha_servicio": "FECHA DEL SERVICIO O VENCIMIENTO",
    "proveedor": "NOMBRE DEL PROVEEDOR",
    "domicilio_proveedor": "DOMICILIO DEL PROVEEDOR",
    "pedido": "NÚMERO DE PEDIDO",
    "producto": "PRODUCTO O SERVICIO",
    "servicio_prestado": "SERVICIO O PROYECTO PRESTADO",
}


ARTICLES = {"el", "la", "los", "las", "un", "una", "se"}
ROLES = {
    "renta": ("arrendataria", "arrendatario", "arrendatario(a)"),
    "consumidor": ("consumidora", "consumidor", "consumidor(a)"),
    "servicios": ("prestadora de servicios", "prestador de servicios", "prestador(a) de servicios"),
}
FEM = {"f", "femenino", "mujer"}
MASC = {"m", "masculino", "hombre"}
ORD = [
    "PRIMERO",
    "SEGUNDO",
    "TERCERO",
    "CUARTO",
    "QUINTO",
    "SEXTO",
    "SÉPTIMO",
    "OCTAVO",
    "NOVENO",
    "DÉCIMO",
    "UNDÉCIMO",
    "DUODÉCIMO",
]


class Story(BaseModel):
    parrafos: list[str]


def _get(m: Mapping[str, Any] | None, key: str) -> Any:
    return (m or {}).get(key)


def _money(x: Any) -> str | None:
    if x in (None, ""):
        return None
    d = Decimal(str(x))
    return f"{fmt_money(d)} ({in_words(d)})"


def _role(kind: str, sex: Any) -> str:
    fem, masc, both = ROLES.get(kind, ROLES["renta"])
    s = str(sex or "").strip().lower()
    return fem if s in FEM else masc if s in MASC else both


def _day(x: Any) -> str | None:
    if isinstance(x, dt.date):
        return fmt_date(x)
    if isinstance(x, str) and x:
        try:
            return fmt_date(dt.date.fromisoformat(x))
        except ValueError:
            return x
    return None


def plain(events: list[Event], nums: dict[str, int], files: dict[str, str]) -> list[str]:
    out = []
    for e in events:
        refs = sorted({nums[files[i]] for i in e.evidence_ids})
        tag = ", ".join(f"Anexo {n}" for n in refs)
        text = e.text.strip().rstrip(".")
        first = text.split(" ", 1)[0]
        if first.lower() in ARTICLES:
            text = first.lower() + text[len(first) :]
        mark = "" if e.verified else f" {UNCONFIRMED}"
        out.append(f"Con fecha {fmt_date(e.date)}, {text} ({tag}){mark}.")
    return out


def check(story: Story, events: list[Event], annexes: set[int] | None = None) -> list[str]:
    ok_d = {e.date for e in events}
    ok_m = {e.amount for e in events if e.amount is not None}
    errs = []
    text = " ".join(story.parrafos)
    # Nada se omite: cada fecha y monto de la cronología debe aparecer en la redacción.
    errs += [f"falta la fecha {fmt_date(d)}" for d in sorted(ok_d - set(dates(text)))]
    errs += [f"falta el monto {fmt_money(m)}" for m in sorted(ok_m - set(amounts(text)))]
    if any(not e.verified for e in events) and UNCONFIRMED not in text:
        errs.append(f"falta la marca {UNCONFIRMED} en los hechos sin confirmar")
    if annexes is not None:
        bad = sorted({int(n) for n in ANNEX.findall(text)} - annexes)
        errs += [f"el Anexo {n} no existe" for n in bad]
    for p in story.parrafos:
        errs += [f"fecha no respaldada: {fmt_date(d)}" for d in dates(p) if d not in ok_d]
        errs += [f"monto no respaldado: {fmt_money(m)}" for m in amounts(p) if m not in ok_m]
        if LAW.search(p):
            errs.append("menciona leyes o artículos; eso va en la sección de fundamento")
    return errs


def write(
    events: list[Event],
    nums: dict[str, int],
    files: dict[str, str],
    notes: list[str],
    llm: BaseChatModel | None,
) -> list[str]:
    base = plain(events, nums, files)
    if llm is None or not events:
        return base
    msg = "Hechos (fecha, hecho, anexos):\n" + "\n".join(base)
    if notes:
        msg += "\n\nCorrige lo que señaló el revisor:\n" + "\n".join(f"- {n}" for n in notes)
    msgs = [SystemMessage(content=PROMPT.read_text(encoding="utf-8")), HumanMessage(content=msg)]
    for _ in range(2):
        try:
            story = ask(llm, msgs, Story)
        except ValidationError:
            return base
        errs = check(story, events, set(nums.values()))
        if not errs:
            return story.parrafos
        msgs.append(HumanMessage(content="Corrige estos problemas:\n" + "\n".join(errs)))
    return base


def sha256(path: str | None) -> str:
    """Huella del archivo tal como se recibió; si no está disponible, queda vacía."""
    try:
        return hashlib.sha256(Path(path or "").read_bytes()).hexdigest()
    except OSError:
        return ""


def context(
    state: Mapping[str, Any],
    events: list[Event],
    nums: dict[str, int],
    files: dict[str, str],
    story: list[str],
    today: dt.date,
) -> dict[str, Any]:
    case = dict(state.get("case_facts") or {})
    strat = {**(state.get("strategy") or {}), **(_get(state.get("user_approval"), "ajustes") or {})}
    bad = set(_get(state.get("review"), "citas_invalidas") or [])
    labels = dict(LABELS)
    if state.get("case_type") == "consumidor":
        labels["contraparte"] = "NOMBRE DEL PROVEEDOR"
    elif state.get("case_type") == "servicios":
        labels["contraparte"] = "NOMBRE DEL CONTRATADOR O CLIENTE"
    vals = {k: case.get(k) for k in labels}
    vals["fecha_salida"] = _day(case.get("fecha_salida"))
    vals["fecha_servicio"] = _day(case.get("fecha_servicio"))
    paths = {Path(p).name: p for p in state.get("files", [])}
    return {
        "v": vals,
        "labels": labels,
        "hoy": fmt_date(today),
        "rol": _role(str(state.get("case_type")), case.get("genero")),
        "ord": ORD,
        "monto": _money(strat.get("monto")),
        "monto_n": fmt_money(Decimal(str(strat["monto"]))) if strat.get("monto") else None,
        "plazo": strat.get("plazo_dias"),
        "siguiente": strat.get("siguiente_paso"),
        "historia": story,
        "citas": [c for c in state.get("legal_basis", []) if _get(c, "id") not in bad],
        "eventos": [
            {
                "fecha": fmt_date(e.date),
                "texto": e.text,
                "monto": fmt_money(e.amount) if e.amount is not None else "",
                "anexos": sorted({nums[files[i]] for i in e.evidence_ids}),
                "verificado": e.verified,
            }
            for e in events
        ],
        "anexos": [
            (f, n, sha256(paths.get(f))) for f, n in sorted(nums.items(), key=itemgetter(1))
        ],
    }


def draft(
    state: Mapping[str, Any], llm: BaseChatModel | None, today: dt.date | None = None
) -> list[Draft]:
    kind = state.get("case_type")
    if kind not in DOCS:
        return []
    facts = [Fact.model_validate(f) for f in state.get("evidence", [])]
    events = [Event.model_validate(e) for e in state.get("timeline", [])]
    nums = {a.file: a.num for a in timeline.annexes(facts, events)}
    files = {f.id: f.file for f in facts}
    notes = list(_get(state.get("review"), "comentarios") or [])
    story = write(events, nums, files, notes, llm)
    ctx = context(state, events, nums, files, story, today or dt.date.today())
    return [
        Draft(
            kind=k, title=t, body=render(tpl, ctx), fmt="text" if tpl.endswith(".txt") else "html"
        )
        for k, t, tpl in DOCS[kind]
    ]


def make_node(llm: BaseChatModel | None) -> Callable[[Mapping[str, Any]], dict[str, Any]]:
    def drafter(state: Mapping[str, Any]) -> dict[str, Any]:
        return {"drafts": draft(state, llm)}

    return drafter
