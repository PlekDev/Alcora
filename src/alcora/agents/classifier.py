"""Clasificador: renta, consumidor o fuera_de_alcance.

1. Palabras clave (Python, determinista): cualquier señal penal, familiar o laboral deriva;
   si renta y consumidor tienen puntajes distintos, gana el mayor.
2. Si no hay señal clara (ningún puntaje o empate), decide el LLM.
   En modo sin LLM, o si el LLM falla, se deriva.
"""

from __future__ import annotations

import re
import unicodedata
from typing import Any

from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel

from alcora.llm import load_prompt, try_structured_call
from alcora.models.schemas import AlcoraState, CaseType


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
    # laboral subordinado (despido/prestaciones LFT)
    "despido",
    "despidieron",
    "despidio",
    "me corrieron",
    "finiquito",
    "liquidacion",
    "patron",
    "salario",
    "aguinaldo",
    "horas extras",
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
    "defectuosa",
    "garantia",
    "garantias",
    "aplicar garantia",
    "aplicar garantias",
    "valida la garantia",
    "no sirve",
    "descompuesto",
    "descompuso",
    "roto",
    "cobro indebido",
    "cobros indebidos",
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

SERVICIOS = [
    "contratador",
    "contratado",
    "contratante",
    "me contrato",
    "me contrataron",
    "prestacion de servicios",
    "prestador de servicios",
    "servicios profesionales",
    "honorarios",
    "freelance",
    "sesiones",
    "no me paga",
    "no me pagan",
    "no pago",
    "me debe",
    "me deben",
    "proyecto entregado",
    "trabajo entregado",
    "obra terminada",
    "factura vencida",
    "recibo de honorarios",
    "cliente no paga",
    "cliente no me paga",
]

# Palabras de consumidor que también se usan al hablar de un depósito de renta o servicios.
AMBIGUOUS = {
    "garantia",
    "garantias",
    "devolucion",
    "reembolso",
    "cobro",
    "cargo",
    "cobraron",
    "ticket",
    "factura",
}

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
    renta = _count(norm, RENTA)
    servicios = _count(norm, SERVICIOS)
    # "garantía", "devolución", "factura", etc. también aparecen en renta o servicios:
    # solo cuentan para consumidor si no hay señal de renta ni de servicios.
    consumidor_words = (
        [w for w in CONSUMIDOR if w not in AMBIGUOUS] if (renta or servicios) else CONSUMIDOR
    )
    consumidor = _count(norm, consumidor_words)
    scores: list[tuple[int, CaseType]] = [
        (renta, "renta"),
        (consumidor, "consumidor"),
        (servicios, "servicios"),
    ]
    scores.sort(key=lambda pair: pair[0], reverse=True)
    if scores[0][0] == 0 or scores[0][0] == scores[1][0]:
        return None
    return scores[0][1]


def classify_llm(text: str) -> CaseType | None:
    result = try_structured_call(
        Classification,
        [SystemMessage(content=load_prompt("classifier")), HumanMessage(content=text)],
    )
    return result.case_type if result else None


def classify_text(text: str) -> CaseType:
    by_keywords = classify_keywords(text)
    if by_keywords is not None:
        return by_keywords
    return classify_llm(text) or "fuera_de_alcance"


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
