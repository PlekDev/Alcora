import datetime as dt
import json
from decimal import Decimal
from pathlib import Path

import pytest
from langchain_core.language_models import FakeListChatModel

from alcora.agents.evidence import Unit, confirmed, make_node, read, units
from alcora.documents import imaging

DEMO = Path(__file__).parents[1] / "data" / "demo" / "renta"


def _reply(*pairs: tuple[str, str]) -> str:
    return json.dumps({"hechos": [{"cita": c, "descripcion": d} for c, d in pairs]})


def test_units() -> None:
    pdf = units(str(DEMO / "contrato_arrendamiento.pdf"))
    assert [u.page for u in pdf] == [1, 2]
    assert pdf[0].text and "Jean Kirschtein" in pdf[0].text
    img = units(str(DEMO / "chat_arrendador.png"))
    assert img[0].image and img[0].page is None


def test_grounded_quotes_only() -> None:
    u = units(str(DEMO / "contrato_arrendamiento.pdf"))[1]
    ok = "LA ARRENDATARIA entrega a EL ARRENDADOR la cantidad de $15,000.00"
    llm = FakeListChatModel(responses=[_reply((ok, "Se entregó el depósito"), ("inventado", "x"))])
    facts = read(u, llm)
    assert len(facts) == 1
    assert facts[0].amount == Decimal("15000.00")
    assert facts[0].page == 2


def test_retry_on_bad_json() -> None:
    u = units(str(DEMO / "acta_entrega.pdf"))[0]
    quote = "En Zapopan, Jalisco, a 30 de septiembre de 2026"
    llm = FakeListChatModel(responses=["no es json", _reply((quote, "Se entregó el inmueble"))])
    facts = read(u, llm)
    assert facts[0].date == dt.date(2026, 9, 30)


def test_node() -> None:
    quote = "30/09/2026 — Lo vi después. No le voy a regresar nada."
    node = make_node(
        FakeListChatModel(
            responses=[_reply((quote, "El arrendador se negó a devolver el depósito"))]
        )
    )
    out = node({"files": [str(DEMO / "chat_arrendador.png")]})
    assert out["timeline"][0].date == dt.date(2026, 9, 30)


def test_description_cannot_add_numbers() -> None:
    ok = "LA ARRENDATARIA entrega a EL ARRENDADOR la cantidad de $15,000.00"
    u = Unit(file="contrato.pdf", page=2, text=f"CLÁUSULA SEGUNDA. {ok} por depósito.")
    facts = read(u, FakeListChatModel(responses=[_reply((ok, "Entregó $18,000.00"))]))
    assert facts[0].text == ok and facts[0].verified


def test_image_facts_need_confirmation(monkeypatch: pytest.MonkeyPatch) -> None:
    u = units(str(DEMO / "chat_arrendador.png"))[0]
    quote = "30/09/2026 — Lo vi después. No le voy a regresar nada."
    llm = FakeListChatModel(responses=[_reply((quote, "Se negó a devolver"))])
    monkeypatch.setattr(imaging, "ocr", lambda png: None)  # sin OCR: no se puede confirmar
    assert not read(u, llm)[0].verified
    ocr_text = "30/09/2026\nLo vi después. No le voy a regresar nada.\n20:31 yy"
    monkeypatch.setattr(imaging, "ocr", lambda png: ocr_text)  # el OCR coincide
    assert read(u, FakeListChatModel(responses=[_reply((quote, "Se negó a devolver"))]))[0].verified


def test_confirmed_rejects_wrong_numbers() -> None:
    ocr_text = "30/09/2026 deposito de $15,000 en garantia"
    assert confirmed("30/09/2026 — deposito de $15,000 en garantia", ocr_text)
    assert not confirmed("30/09/2026 — deposito de $17,000 en garantia", ocr_text)
    assert not confirmed("01/10/2026 — deposito de $15,000 en garantia", ocr_text)
    assert not confirmed("texto que no aparece en la imagen para nada", ocr_text)
    assert not confirmed("30/09/2026 — deposito de $15,000", None)


def test_offline_extraction_from_pdfs() -> None:
    node = make_node(None)
    out = node(
        {
            "files": [
                str(DEMO / "contrato_arrendamiento.pdf"),
                str(DEMO / "acta_entrega.pdf"),
            ]
        }
    )
    assert out["evidence"]
    assert any(f.amount == Decimal("15000.00") for f in out["evidence"])
    assert any(e.date == dt.date(2026, 9, 30) for e in out["timeline"])
