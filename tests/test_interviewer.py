import json

from langchain_core.language_models import FakeListChatModel
from langchain_core.messages import HumanMessage

from alcora.agents.interviewer import interviewer
from alcora.llm import set_chat_model
from alcora.models.schemas import AlcoraState


def test_entrevistador_pregunta_solo_datos_faltantes_y_no_repite() -> None:
    turno1_json = json.dumps(
        {
            "case_hint": "renta",
            "summary": "No me devuelven mi depósito de renta.",
            "state": None,
            "city": "Guadalajara",
            "counterparty": None,
            "amount_mxn": 12000,
            "start_date": None,
            "end_date": None,
            "extra": {},
            "follow_up_question": (
                "¿Cómo se llama tu arrendador y en qué fecha entregaste el departamento?"
            ),
        }
    )
    turno2_json = json.dumps(
        {
            "case_hint": "renta",
            "summary": "No me devuelven mi depósito de renta en Guadalajara.",
            "state": None,
            "city": None,
            "counterparty": "Inmobiliaria Ficticia",
            "amount_mxn": None,
            "start_date": None,
            "end_date": "2026-10-01",
            "extra": {
                "nombre": "Ana García",
                "domicilio": "Calle Roble 45, Guadalajara",
                "estado_entrega": "Entregué llaves y el depa quedó limpio",
            },
            "follow_up_question": "",
        }
    )
    set_chat_model(FakeListChatModel(responses=[turno1_json, turno2_json]))

    state: AlcoraState = {
        "messages": [
            HumanMessage(
                content="Renté un depa en Guadalajara y no me regresan mis $12,000 de depósito."
            )
        ]
    }
    out1 = interviewer(state)
    assert out1["case_facts"].state == "Jalisco"
    assert out1["case_facts"].amount_mxn == 12000
    assert "nombre del arrendador o inmobiliaria" in out1["missing_info"]
    assert "monto del depósito en garantía (en pesos)" not in out1["missing_info"]

    state2: AlcoraState = {
        "case_facts": out1["case_facts"],
        "messages": [
            *state["messages"],
            *out1["messages"],
            HumanMessage(content="Es Inmobiliaria Ficticia y entregué el depa el 2026-10-01."),
        ],
    }
    out2 = interviewer(state2)
    assert out2["missing_info"] == []
    assert out2["case_facts"].state == "Jalisco"
    assert out2["case_facts"].city == "Guadalajara"
    assert out2["case_facts"].amount_mxn == 12000
    assert out2["case_facts"].counterparty == "Inmobiliaria Ficticia"
    assert str(out2["case_facts"].end_date) == "2026-10-01"


def test_entrevistador_fuera_de_alcance_pasa_directo() -> None:
    out = interviewer(
        {"messages": [HumanMessage(content="Mi patrón me despidió sin pagarme el finiquito.")]}
    )
    assert out["missing_info"] == []
    assert "finiquito" in out["case_facts"].summary.lower()


def test_entrevistador_consumidor_pide_faltantes() -> None:
    turno_json = json.dumps(
        {
            "case_hint": "consumidor",
            "summary": "Compré un producto y llegó roto.",
            "counterparty": "Tienda Ficticia",
            "amount_mxn": None,
            "start_date": None,
            "extra": {},
            "follow_up_question": "",
        }
    )
    set_chat_model(FakeListChatModel(responses=[turno_json]))
    out = interviewer(
        {"messages": [HumanMessage(content="Compré algo en Tienda Ficticia y llegó roto.")]}
    )
    assert any("monto" in item for item in out["missing_info"])
    assert any("fecha" in item for item in out["missing_info"])
    assert "nombre de la tienda o proveedor" not in out["missing_info"]


def test_entrevistador_sin_llm_extrae_ciudad_monto_y_fecha() -> None:
    set_chat_model(None)
    out = interviewer(
        {
            "messages": [
                HumanMessage(
                    content=(
                        "Vivía en Guadalajara, salí hace 2 meses y mi arrendador "
                        "Carlos Mendoza no me regresa mis $12,000 de depósito."
                    )
                )
            ]
        }
    )
    facts = out["case_facts"]
    assert facts.city == "Guadalajara"
    assert facts.state == "Jalisco"
    assert facts.amount_mxn == 12000
    assert facts.extra.get("fecha_salida") == "hace 2 meses"
    assert facts.counterparty == "Carlos Mendoza"
    assert any("domicilio" in m or "dirección" in m for m in out["missing_info"])
    assert any("nombre" in m for m in out["missing_info"])


def test_entrevistador_sin_llm_acepta_hace_un_mes_y_respuesta_corta() -> None:
    set_chat_model(None)
    out1 = interviewer(
        {
            "messages": [
                HumanMessage(
                    content="Compré un celular hace un mes por $3,500 y no me aplican garantía."
                )
            ]
        }
    )
    assert out1["case_facts"].extra.get("fecha_compra") == "hace un mes"
    assert "nombre de la tienda o proveedor" in out1["missing_info"]

    out2 = interviewer(
        {
            "case_facts": out1["case_facts"],
            "messages": [
                HumanMessage(
                    content="Compré un celular hace un mes por $3,500 y no me aplican garantía."
                ),
                *out1["messages"],
                HumanMessage(content="Amazon"),
            ],
        }
    )
    assert out2["case_facts"].counterparty == "Amazon"
    assert "nombre de la tienda o proveedor" not in out2["missing_info"]
