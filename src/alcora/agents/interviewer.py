"""Agente entrevistador: recopila datos mínimos del caso sin repetir preguntas."""

from __future__ import annotations

import re
import unicodedata
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Any, Literal

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from pydantic import BaseModel, Field

from alcora.agents.classifier import classify_keywords
from alcora.llm import load_prompt, try_structured_call
from alcora.models.schemas import AlcoraState, CaseFacts

CaseHint = Literal["renta", "consumidor", "servicios", "fuera_de_alcance", "desconocido"]

_JALISCO_CITIES: dict[str, str] = {
    "guadalajara": "Guadalajara",
    "zapopan": "Zapopan",
    "tlaquepaque": "Tlaquepaque",
    "san pedro tlaquepaque": "San Pedro Tlaquepaque",
    "tonala": "Tonalá",
    "tlajomulco": "Tlajomulco de Zúñiga",
    "tlajomulco de zuniga": "Tlajomulco de Zúñiga",
    "el salto": "El Salto",
    "puerto vallarta": "Puerto Vallarta",
    "chapala": "Chapala",
    "tepatitlan": "Tepatitlán",
    "lagos de moreno": "Lagos de Moreno",
    "ocotlan": "Ocotlán",
}

_AMOUNT_RE = re.compile(
    r"(?:\$\s*([0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)(?:\.[0-9]{1,2})?"
    r"|([0-9]{1,3}(?:,[0-9]{3})+|[0-9]+(?:\.[0-9]{1,2})?)\s*(?:pesos|mxn)\b)",
    re.IGNORECASE,
)
_ISO_DATE_RE = re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b")
_DMY_DATE_RE = re.compile(r"\b(\d{1,2})/(\d{1,2})/(\d{4})\b")
_REL_DATE_RE = re.compile(
    r"\b(?:hace\s+(?:\d+|un|una|dos|tres|cuatro|cinco|seis)\s+(?:d[ií]as?|semanas?|mes(?:es)?|a[ñn]os?)"
    r"|el\s+\d{1,2}\s+de\s+[a-záéíóú]+(?:\s+de\s+\d{4})?"
    r"|en\s+(?:enero|febrero|marzo|abril|mayo|junio|julio|agosto|septiembre|"
    r"octubre|noviembre|diciembre)(?:\s+de\s+\d{4})?"
    r"|ayer|antier|anteayer)\b",
    re.IGNORECASE,
)
_COUNTERPARTY_RE = re.compile(
    r"\b(?:arrendador(?:a)?|inmobiliaria|casero|casera|tienda|proveedor|contratador(?:a)?|contratante|cliente|empresa)\s+"
    r"(?:se\s+llama\s+|es\s+)?([A-ZÁÉÍÓÚÑ][\wÁÉÍÓÚÑáéíóúñ.]*"
    r"(?:\s+[A-ZÁÉÍÓÚÑ][\wÁÉÍÓÚÑáéíóúñ.]*){0,4})",
)


_EMAIL_RE = re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b")
_PHONE_RE = re.compile(r"\b(?:\+?52\s*)?(\d{10})\b")
_NAME_RE = re.compile(
    r"\b(?:me\s+llamo|mi\s+nombre\s+es|soy)\s+([A-ZÁÉÍÓÚÑ][a-záéíóúñ]+"
    r"(?:\s+[A-ZÁÉÍÓÚÑ][a-záéíóúñ]+){1,3})",
)


class InterviewerOutput(BaseModel):
    """Salida estructurada que extrae el LLM en cada turno de entrevista."""

    case_hint: CaseHint = "desconocido"
    summary: str = ""
    state: str | None = None
    city: str | None = None
    counterparty: str | None = None
    amount_mxn: Decimal | None = None
    start_date: date | None = None
    end_date: date | None = None
    extra: dict[str, str] = Field(default_factory=dict)
    follow_up_question: str = ""


def _normalize(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text.lower())
    return "".join(c for c in decomposed if not unicodedata.combining(c))


def _infer_state(facts: CaseFacts) -> CaseFacts:
    if facts.state:
        return facts
    if facts.city and _normalize(facts.city).strip() in _JALISCO_CITIES:
        return facts.model_copy(update={"state": "Jalisco"})
    return facts


def _extract_city(text: str) -> str | None:
    norm = _normalize(text)
    for key in sorted(_JALISCO_CITIES, key=len, reverse=True):
        if re.search(rf"\b{re.escape(key)}\b", norm):
            return _JALISCO_CITIES[key]
    return None


def _extract_amount(text: str) -> Decimal | None:
    match = _AMOUNT_RE.search(text)
    if not match:
        return None
    raw = (match.group(1) or match.group(2) or "").replace(",", "")
    try:
        value = Decimal(raw)
        return value if value > 0 else None
    except InvalidOperation:
        return None


def _extract_date(text: str) -> tuple[date | None, str | None]:
    iso = _ISO_DATE_RE.search(text)
    if iso:
        try:
            return date(int(iso.group(1)), int(iso.group(2)), int(iso.group(3))), None
        except ValueError:
            pass
    dmy = _DMY_DATE_RE.search(text)
    if dmy:
        try:
            return date(int(dmy.group(3)), int(dmy.group(2)), int(dmy.group(1))), None
        except ValueError:
            pass
    rel = _REL_DATE_RE.search(text)
    if rel:
        return None, rel.group(0).strip()
    return None, None


def _fallback_extract(
    text: str,
    hint: CaseHint,
    *,
    summary_text: str | None = None,
) -> InterviewerOutput:
    """Extracción determinista en Python cuando no hay LLM disponible."""
    city = _extract_city(text)
    state = "Jalisco" if city is not None else None
    if state is None and "jalisco" in _normalize(text):
        state = "Jalisco"
    amount = _extract_amount(text)
    parsed_date, rel_date = _extract_date(text)
    cp_match = _COUNTERPARTY_RE.search(text)
    counterparty = cp_match.group(1).strip() if cp_match else None

    extra: dict[str, str] = {}
    email_match = _EMAIL_RE.search(text)
    if email_match:
        extra["correo"] = email_match.group(0)
    phone_match = _PHONE_RE.search(text)
    if phone_match:
        extra["telefono"] = phone_match.group(1)
    name_match = _NAME_RE.search(text)
    if name_match:
        extra["nombre"] = name_match.group(1).strip()

    start_date: date | None = None
    end_date: date | None = None
    if hint == "renta":
        end_date = parsed_date
        if rel_date and parsed_date is None:
            extra["fecha_salida"] = rel_date
    elif hint == "consumidor":
        start_date = parsed_date
        if rel_date and parsed_date is None:
            extra["fecha_compra"] = rel_date
    elif hint == "servicios":
        end_date = parsed_date
        if rel_date and parsed_date is None:
            extra["fecha_servicio"] = rel_date

    # Si es una respuesta corta de 1 a 3 palabras (p. ej. "amazon") sin monto ni fecha,
    # puede ser el nombre directo de la tienda/arrendador que se acaba de preguntar.
    stripped = text.strip()
    if (
        counterparty is None
        and amount is None
        and parsed_date is None
        and rel_date is None
        and 1 <= len(stripped.split()) <= 3
        and len(stripped) >= 3
        and not stripped.isdigit()
    ):
        counterparty = stripped

    return InterviewerOutput(
        case_hint=hint,
        summary=(summary_text or text).strip(),
        state=state,
        city=city,
        counterparty=counterparty,
        amount_mxn=amount,
        start_date=start_date,
        end_date=end_date,
        extra=extra,
    )


def merge_case_facts(existing: CaseFacts | None, extracted: InterviewerOutput) -> CaseFacts:
    """Combina hechos previos con los recién extraídos sin sobrescribir datos válidos."""
    base = existing or CaseFacts()
    merged_extra = {**base.extra, **{k: v for k, v in extracted.extra.items() if v}}
    merged = CaseFacts(
        summary=extracted.summary.strip() or base.summary,
        state=extracted.state or base.state,
        city=extracted.city or base.city,
        counterparty=extracted.counterparty or base.counterparty,
        amount_mxn=extracted.amount_mxn if extracted.amount_mxn is not None else base.amount_mxn,
        start_date=extracted.start_date or base.start_date,
        end_date=extracted.end_date or base.end_date,
        extra=merged_extra,
    )
    return _infer_state(merged)


def compute_missing_info(facts: CaseFacts, case_hint: CaseHint) -> list[str]:
    """Determina en Python los datos mínimos que aún faltan según el tipo de caso."""
    if case_hint == "fuera_de_alcance":
        return []

    if case_hint == "desconocido":
        if not facts.summary.strip():
            return [
                "descripción de tu problema (renta en Jalisco, compra/garantía o servicios impagos)"
            ]
        return ["confirmar si es sobre renta, una compra/garantía o servicios que no te pagaron"]

    missing: list[str] = []
    if case_hint == "renta":
        if not facts.state and not facts.city:
            missing.append("ciudad y estado donde está el inmueble")
        if not facts.extra.get("domicilio"):
            missing.append("dirección del inmueble rentado")
        if facts.amount_mxn is None and "monto" not in facts.extra:
            missing.append("monto del depósito en garantía (en pesos)")
        if not facts.counterparty and "arrendador" not in facts.extra:
            missing.append("nombre del arrendador o inmobiliaria")
        if facts.end_date is None and "fecha_salida" not in facts.extra:
            missing.append("fecha aproximada en que entregaste el inmueble")
        if not facts.extra.get("estado_entrega"):
            missing.append(
                "si firmaron acta de entrega / devolviste llaves y qué respondió el arrendador"
            )
        if not facts.extra.get("nombre"):
            missing.append("tu nombre completo y correo o teléfono para la carta")
        return missing

    if case_hint == "servicios":
        if not facts.state and not facts.city:
            missing.append("ciudad y estado donde prestaste el servicio")
        if not facts.counterparty and "contratador" not in facts.extra:
            missing.append("nombre del contratador o cliente que te debe el pago")
        if not facts.extra.get("servicio_prestado"):
            missing.append("qué servicio, sesiones o proyecto entregaste exactamente")
        if facts.amount_mxn is None and "monto" not in facts.extra:
            missing.append("monto total que te adeudan (en pesos)")
        if facts.end_date is None and "fecha_servicio" not in facts.extra:
            missing.append("fecha aproximada en que entregaste el trabajo o venció el pago")
        if not facts.extra.get("acuerdo_pago"):
            missing.append(
                "si hay contrato, cotización o mensajes del acuerdo y qué respondió al cobrarle"
            )
        if not facts.extra.get("nombre"):
            missing.append("tu nombre completo y correo o teléfono para la carta")
        return missing

    # consumidor
    if not facts.summary.strip():
        missing.append("qué ocurrió con el producto o servicio")
    if not facts.extra.get("producto"):
        missing.append("producto o servicio específico y número de pedido o ticket (si lo tienes)")
    if not facts.counterparty and "proveedor" not in facts.extra:
        missing.append("nombre de la tienda o proveedor")
    if facts.amount_mxn is None and "monto" not in facts.extra:
        missing.append("monto pagado o cobro reclamado (en pesos)")
    if facts.start_date is None and "fecha_compra" not in facts.extra:
        missing.append("fecha aproximada de la compra o del cobro")
    if not facts.extra.get("contacto_previo"):
        missing.append("si ya reclamaste al proveedor y qué te respondieron")
    if not facts.extra.get("nombre"):
        missing.append("tu nombre completo y domicilio o contacto para el reclamo y queja Profeco")
    return missing


def _conversation_text(state: AlcoraState) -> str:
    parts: list[str] = []
    for msg in state.get("messages", []):
        if isinstance(msg.content, str) and msg.content.strip():
            role = "Usuario" if msg.type == "human" else "Alcora"
            parts.append(f"{role}: {msg.content}")
    return "\n".join(parts)


def _human_text(state: AlcoraState) -> str:
    return "\n".join(
        msg.content
        for msg in state.get("messages", [])
        if msg.type == "human" and isinstance(msg.content, str)
    )


def _build_question(missing_info: list[str], llm_question: str) -> str:
    if not missing_info:
        return (
            "Gracias, ya tengo la información mínima necesaria. "
            "Voy a analizar tu caso y preparar la ruta sugerida."
        )
    if len(missing_info) == 1:
        fallback = f"Para continuar, ¿me podrías compartir el siguiente dato: {missing_info[0]}?"
    else:
        shown = missing_info[:4]
        bullets = "\n".join(f"- {item}" for item in shown)
        fallback = (
            f"Para preparar un reclamo completo y profundo necesito unos datos más:\n{bullets}"
        )
    cleaned = llm_question.strip()
    if cleaned and any(
        any(tok in _normalize(cleaned) for tok in _normalize(item).split() if len(tok) >= 4)
        for item in missing_info[:4]
    ):
        return cleaned
    return fallback


def interviewer(state: AlcoraState) -> dict[str, Any]:
    """Nodo entrevistador: extrae hechos, calcula faltantes y responde al usuario."""
    existing_facts = state.get("case_facts")
    human_only = _human_text(state)
    kw_hint = classify_keywords(human_only)

    if kw_hint == "fuera_de_alcance":
        summary = (existing_facts.summary if existing_facts else "") or human_only.strip()
        facts = CaseFacts(
            **(existing_facts.model_dump() if existing_facts else {}),
        )
        if not facts.summary:
            facts = facts.model_copy(update={"summary": summary})
        return {
            "case_facts": facts,
            "missing_info": [],
            "messages": [
                AIMessage(
                    content="Gracias por contarnos tu situación. Revisaré si Alcora puede ayudarte."
                )
            ],
        }

    facts_json = existing_facts.model_dump_json() if existing_facts else "{}"
    convo = _conversation_text(state)
    user_prompt = f"Hechos acumulados hasta ahora (JSON):\n{facts_json}\n\nConversación:\n{convo}"

    fallback_hint: CaseHint = kw_hint or "desconocido"
    extracted = try_structured_call(
        InterviewerOutput,
        [
            SystemMessage(content=load_prompt("interviewer")),
            HumanMessage(content=user_prompt),
        ],
    )
    if extracted is None:
        last_human = next(
            (
                m.content.strip()
                for m in reversed(state.get("messages", []))
                if m.type == "human" and isinstance(m.content, str)
            ),
            human_only,
        )
        extracted = _fallback_extract(last_human, fallback_hint, summary_text=human_only)

    effective_hint: CaseHint = extracted.case_hint
    if effective_hint == "desconocido" and kw_hint is not None:
        effective_hint = kw_hint

    merged_facts = merge_case_facts(existing_facts, extracted)
    missing = compute_missing_info(merged_facts, effective_hint)
    reply = _build_question(missing, extracted.follow_up_question)

    return {
        "case_facts": merged_facts,
        "missing_info": missing,
        "messages": [AIMessage(content=reply)],
    }
