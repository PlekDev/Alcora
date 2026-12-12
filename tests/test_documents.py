import datetime as dt
import json
from decimal import Decimal
from pathlib import Path
from typing import Any

import pymupdf
from langchain_core.language_models import FakeListChatModel

from alcora.agents.drafter import draft
from alcora.documents.models import Fact
from alcora.documents.pdf import deliver
from alcora.documents.timeline import build

DEMO = Path(__file__).parents[1] / "data" / "demo" / "renta"
TODAY = dt.date(2026, 12, 10)


def _state(**extra: Any) -> dict[str, Any]:
    facts = [
        Fact(
            id="c:2:1",
            file="contrato_arrendamiento.pdf",
            page=2,
            quote="q",
            text="La arrendataria entregó el depósito",
            date=dt.date(2025, 9, 25),
            amount=Decimal("15000"),
        ),
        Fact(
            id="a:1:1",
            file="acta_entrega.pdf",
            page=1,
            quote="q",
            text="Se entregó el inmueble en buen estado",
            date=dt.date(2026, 9, 30),
        ),
        Fact(
            id="h:0:1",
            file="chat_arrendador.png",
            quote="q",
            text="El arrendador se negó a devolver el depósito alegando daños",
            date=dt.date(2026, 9, 30),
        ),
    ]
    return {
        "case_type": "renta",
        "case_facts": {
            "genero": "F",
            "nombre": "Mikasa Ackerman",
            "contraparte": "Jean Kirschtein",
            "correo": "Jessica.pro@ejemplo.com",
            "ciudad": "Zapopan",
            "fecha_salida": "2026-09-30",
        },
        "evidence": facts,
        "timeline": build(facts),
        "strategy": {"monto": 15000, "plazo_dias": 10},
        "legal_basis": [{"id": "x", "norma": "Norma de prueba", "articulo": "1", "texto": "t"}],
        "files": [
            str(DEMO / f)
            for f in ("contrato_arrendamiento.pdf", "acta_entrega.pdf", "chat_arrendador.png")
        ],
        **extra,
    }


def test_plain_draft() -> None:
    drafts = {d.kind: d for d in draft(_state(), None, TODAY)}
    carta = drafts["carta_requerimiento"].body
    assert "$15,000.00" in carta and "10 de diciembre de 2026" in carta
    assert "(Anexo 1)" in carta and "Norma de prueba" in carta
    assert "QUINCE MIL PESOS 00/100 M.N." in carta and "PRIMERO.-" in carta
    assert "[DOMICILIO DEL INMUEBLE]" in carta
    assert "30 de septiembre de 2026" in drafts["mensaje"].body
    assert "arrendataria del inmueble" in carta


def test_rejects_invented_amount() -> None:
    bad = json.dumps({"parrafos": ["El 25 de septiembre de 2025 pagué $18,000.00 (Anexo 1)."]})
    good = json.dumps(
        {
            "parrafos": [
                "El 25 de septiembre de 2025 entregué $15,000.00 (Anexo 1).",
                "El 30 de septiembre de 2026 entregué el inmueble (Anexo 2).",
                "Ese día el arrendador se negó a devolver el depósito (Anexo 3).",
            ]
        }
    )
    carta = draft(_state(), FakeListChatModel(responses=[bad, good]), TODAY)[0].body
    assert "$18,000.00" not in carta and "entregué $15,000.00" in carta


def test_review_drops_citation() -> None:
    carta = draft(_state(review={"citas_invalidas": ["x"]}), None, TODAY)[0].body
    assert "Norma de prueba" not in carta and "PENDIENTE DE VERIFICAR" in carta


def test_pdf_with_annexes(tmp_path: Path) -> None:
    s = _state(out_dir=str(tmp_path))
    s["drafts"] = draft(s, None, TODAY)
    out = {d.kind: d.path for d in deliver(s)["deliverables"]}
    assert out["mensaje"].endswith(".txt")
    with pymupdf.open(out["carta_requerimiento"]) as doc:
        text = "".join(p.get_text() for p in doc)
        assert doc.page_count >= 1 + 2 + 1 + 1
        assert "Anexo 1: contrato_arrendamiento.pdf" in text
        assert "Anexo 3: chat_arrendador.png" in text
        assert f"Hoja {doc.page_count} de {doc.page_count}" in text


def test_rejects_omitted_fact_and_bad_annex() -> None:
    short = json.dumps(
        {"parrafos": ["El 25 de septiembre de 2025 entregué $15,000.00 (Anexo 9)."]}
    )
    good = json.dumps(
        {
            "parrafos": [
                "El 25 de septiembre de 2025 entregué $15,000.00 (Anexo 1).",
                "El 30 de septiembre de 2026 entregué el inmueble y se negó la devolución "
                "(Anexo 2).",
            ]
        }
    )
    carta = draft(_state(), FakeListChatModel(responses=[short, good]), TODAY)[0].body
    assert "Anexo 9" not in carta and "se negó la devolución" in carta


def test_annex_hash_and_unverified_mark() -> None:
    s = _state()
    s["timeline"][0].verified = False
    drafts = {d.kind: d for d in draft(s, None, TODAY)}
    assert "SHA-256: " in drafts["carta_requerimiento"].body
    assert "POR CONFIRMAR" in drafts["cronologia"].body
    assert '<span class="falta">[POR CONFIRMAR]</span>' in drafts["carta_requerimiento"].body


def test_llm_must_keep_unconfirmed_mark() -> None:
    s = _state()
    s["timeline"][0].verified = False
    paras = [
        "El 25 de septiembre de 2025 entregué $15,000.00 (Anexo 1)",
        "El 30 de septiembre de 2026 entregué el inmueble (Anexo 2).",
        "Ese día se negó a devolver el depósito (Anexo 3).",
    ]
    bad = json.dumps({"parrafos": paras})
    paras[0] += " [POR CONFIRMAR]."
    good = json.dumps({"parrafos": paras})
    carta = draft(s, FakeListChatModel(responses=[bad, good]), TODAY)[0].body
    assert carta.count("[POR CONFIRMAR]") == 1
