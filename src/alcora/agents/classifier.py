"""Clasificador: renta, consumidor o fuera_de_alcance.

1. Palabras clave (Python, determinista): cualquier señal penal, familiar o laboral deriva;
   si renta y consumidor tienen puntajes distintos, gana el mayor.
2. Si no hay señal clara (ningún puntaje o empate) y `CLASSIFIER_USE_LLM=true`,
   decide el LLM. Si el LLM falla, se deriva.
"""

from __future__ import annotations

import logging
import re
import unicodedata
from typing import Any

from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel

from alcora.config import get_settings
from alcora.llm import load_prompt, structured_call
from alcora.models.schemas import AlcoraState, CaseType

log = logging.getLogger(__name__)


class Classification(BaseModel):
    case_type: CaseType
    reason: str = ""


OUT_OF_SCOPE = [
    # penal
    "denuncia",
    "ministerio publico",
    "fiscalia",
    "delito",
    "fraude",
    "robo",
    "amenaza",
    "golpe",
    "agresion",
    "carpeta de investigacion",
    # familiar
    "divorcio",
    "pension alimenticia",
    "custodia",
    "patria potestad",
    "herencia",
    "testamento",
    "violencia familiar",
    # laboral
    "despido",
    "despidieron",
    "despidio",
    "me corrieron",
    "finiquito",
    "liquidacion",
    "patron",
    "salario",
    "imss",
    "infonavit",
    "junta de conciliacion",
    "centro de conciliacion laboral",
    # desalojo y otros fuera del MVP
    "desalojo",
    "lanzamiento",
    "embargo",
]

RENTA = [
    "deposito",
    "arrendador",
    "arrendadora",
    "arrendatario",
    "arrendamiento",
    "renta",
    "rentaba",
    "casero",
    "casera",
    "departamento",
    "depa",
    "inquilino",
    "contrato de renta",
    "mes de garantia",
    "garantia de la renta",
    "me sali",
    "entregue las llaves",
]

CONSUMIDOR = [
    "compra",
    "compre",
    "pedido",
    "no llego",
    "producto",
    "defectuoso",
    "garantia",
    "tienda",
    "proveedor",
    "reembolso",
    "devolucion",
    "cobro",
    "cargo",
    "cobraron",
    "profeco",
    "envio",
    "paqueteria",
    "factura",
    "ticket",
    "atencion a clientes",
    "en linea",
    "mercado",
    "amazon",
    "liverpool",
]

REFERRAL = (
    "Tu caso parece ser de un tipo que Alcora todavía no atiende (por ejemplo penal, "
    "familiar o laboral). Te recomendamos buscar asesoría profesional o una clínica "
    "jurídica gratuita, como las de las facultades de Derecho de tu ciudad o la "
    "Procuraduría Social del Estado de Jalisco. Alcora no sustituye a un abogado."
)


def _normalize(text: str) -> str:
    text = unicodedata.normalize("NFKD", text.lower())
    return "".join(c for c in text if not unicodedata.combining(c))


def _count(text: str, words: list[str]) -> int:
    return sum(1 for w in words if re.search(rf"\b{re.escape(w)}\b", text))


def classify_keywords(text: str) -> CaseType | None:
    """Clasifica por palabras clave. `None` si no hay señal clara."""
    norm = _normalize(text)
    if _count(norm, OUT_OF_SCOPE) > 0:
        return "fuera_de_alcance"
    renta, consumidor = _count(norm, RENTA), _count(norm, CONSUMIDOR)
    if renta == consumidor:
        return None
    return "renta" if renta > consumidor else "consumidor"


def classify_llm(text: str) -> CaseType:
    result = structured_call(
        Classification,
        [SystemMessage(content=load_prompt("classifier")), HumanMessage(content=text)],
    )
    return result.case_type


def classify_text(text: str, use_llm: bool | None = None) -> CaseType:
    by_keywords = classify_keywords(text)
    if by_keywords is not None:
        return by_keywords
    if use_llm is None:
        use_llm = get_settings().classifier_use_llm
    if not use_llm:
        return "fuera_de_alcance"
    try:
        return classify_llm(text)
    except Exception:
        log.exception("El clasificador LLM falló; se deriva el caso")
        return "fuera_de_alcance"


def _case_text(state: AlcoraState) -> str:
    parts: list[str] = []
    facts = state.get("case_facts")
    if facts is not None:
        parts.append(facts.summary)
    for msg in state.get("messages", []):
        if msg.type == "human" and isinstance(msg.content, str):
            parts.append(msg.content)
    return "\n".join(parts)


def classifier(state: AlcoraState) -> dict[str, Any]:
    case_type = classify_text(_case_text(state))
    update: dict[str, Any] = {"case_type": case_type}
    if case_type == "fuera_de_alcance":
        update["referral"] = REFERRAL
    return update
