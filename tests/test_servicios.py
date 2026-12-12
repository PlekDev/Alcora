from pathlib import Path

import pymupdf
from langchain_core.messages import HumanMessage
from langgraph.types import Command

from alcora.agents.classifier import classify_keywords
from alcora.agents.interviewer import interviewer
from alcora.config import get_settings
from alcora.graph import compile_graph
from alcora.llm import set_chat_model
from alcora.rag import LegalRetriever


def test_clasificador_detecta_servicios_impagos() -> None:
    assert (
        classify_keywords("El contratador no me paga mis honorarios de 4 sesiones") == "servicios"
    )
    assert (
        classify_keywords("Me contrataron para un proyecto entregado y el cliente no me paga")
        == "servicios"
    )


def test_rag_servicios_recupera_ccjal_honorarios() -> None:
    retriever = LegalRetriever()
    hits = retriever.search(
        "contratador no paga honorarios por servicios prestados",
        case_type="servicios",
        top_k=4,
    )
    ids = {h.citation_id for h in hits}
    assert ids & {"ccjal-2254", "ccjal-2271", "ccjal-2274"}
    assert all(h.case_type == "servicios" for h in hits)


def test_entrevistador_servicios_sin_llm_extrae_hechos() -> None:
    set_chat_model(None)
    out = interviewer(
        {
            "messages": [
                HumanMessage(
                    content=(
                        "Di 4 sesiones en Guadalajara hace 2 semanas y el contratador "
                        "Estudio Alfa no me paga mis $6,000 de honorarios."
                    )
                )
            ]
        }
    )
    facts = out["case_facts"]
    assert facts.city == "Guadalajara"
    assert facts.state == "Jalisco"
    assert facts.amount_mxn == 6000
    assert facts.counterparty == "Estudio Alfa"
    assert any("servicio" in item for item in out["missing_info"])
    assert any("acuerdo" in item for item in out["missing_info"])


def test_servicios_de_punta_a_punta_genera_pdf(tmp_path: Path, monkeypatch: object) -> None:
    import json

    import pytest
    from langchain_core.language_models import FakeListChatModel

    assert isinstance(monkeypatch, pytest.MonkeyPatch)
    monkeypatch.setenv("OUTPUT_DIR", str(tmp_path))
    get_settings.cache_clear()
    respuesta = json.dumps(
        {
            "case_hint": "servicios",
            "summary": "El contratador Estudio Alfa no paga $6,000 por 4 sesiones en Guadalajara.",
            "state": "Jalisco",
            "city": "Guadalajara",
            "counterparty": "Estudio Alfa",
            "amount_mxn": "6000",
            "end_date": "2026-11-10",
            "extra": {
                "nombre": "Luis Torres",
                "correo": "luis@ejemplo.com",
                "servicio_prestado": "4 sesiones de capacitación",
                "acuerdo_pago": "Cotización aprobada por correo; dejó de responder",
            },
            "follow_up_question": "",
        }
    )
    set_chat_model(FakeListChatModel(responses=[respuesta] + ["x"] * 10))

    g = compile_graph()
    cfg = {"configurable": {"thread_id": "svc-e2e"}}
    g.invoke(
        {
            "case_id": "svc-e2e",
            "messages": [
                HumanMessage(
                    content=(
                        "Di 4 sesiones en Guadalajara el 2026-11-10 y el contratador "
                        "Estudio Alfa no me paga mis $6,000 de honorarios."
                    )
                )
            ],
        },
        cfg,  # type: ignore[arg-type]
    )
    assert g.get_state(cfg).next == ("aprobacion",)  # type: ignore[arg-type]
    g.invoke(Command(resume={"approved": True}), cfg)  # type: ignore[arg-type]
    values = g.get_state(cfg).values  # type: ignore[arg-type]
    assert values["case_type"] == "servicios"
    assert values["review"].approved is True
    names = {d.name for d in values["deliverables"]}
    assert names == {"requerimiento_pago", "cronologia", "mensaje_corto"}
    carta = next(d for d in values["deliverables"] if d.name == "requerimiento_pago")
    assert Path(carta.path).is_file()
    with pymupdf.open(carta.path) as doc:
        text = "".join(page.get_text() for page in doc)
    assert "Código Civil del Estado de Jalisco" in text
