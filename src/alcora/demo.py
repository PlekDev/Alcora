"""Casos ficticios compartidos y `make ejemplo`.

Archivo compartido: avisa en `estado/` antes de cambiarlo.
Todos los datos son inventados. No agregues datos de personas reales.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

from langchain_core.messages import HumanMessage
from langchain_core.runnables import RunnableConfig
from langgraph.types import Command

from alcora.models.schemas import AlcoraState, CaseFacts, CaseType


@dataclass(frozen=True)
class DemoCase:
    id: str
    expected_type: CaseType
    messages: list[str]
    facts: CaseFacts
    files: list[str] = field(default_factory=list)  # nombres en data/demo/


RENTA = DemoCase(
    id="demo-renta",
    expected_type="renta",
    messages=[
        "Vivo en Guadalajara. Me salí del departamento hace 2 meses y el arrendador "
        "no me regresa mis $12,000 de depósito. Le entregué las llaves y el depa quedó bien.",
        "El arrendador es Arrendador Ficticio S.A. de C.V.",
        "Entregué el departamento el 1 de octubre de 2026.",
    ],
    facts=CaseFacts(
        summary="El arrendador no devuelve el depósito en garantía tras terminar el contrato.",
        state="Jalisco",
        city="Guadalajara",
        counterparty="Arrendador Ficticio S.A. de C.V.",
        amount_mxn=Decimal("12000"),
        start_date=date(2025, 1, 1),
        end_date=date(2026, 10, 1),
    ),
    files=["contrato_renta.pdf", "chat_arrendador.png", "foto_sala.jpg"],
)

CONSUMIDOR = DemoCase(
    id="demo-consumidor",
    expected_type="consumidor",
    messages=[
        "Compré una lavadora en una tienda en línea, pagué $8,500 y el pedido nunca llegó. "
        "Atención a clientes no me da reembolso.",
        "La tienda es Tienda Ficticia en Línea.",
        "La compra fue el 15 de septiembre de 2026.",
    ],
    facts=CaseFacts(
        summary="Compra en línea pagada que no fue entregada; el proveedor no reembolsa.",
        state="Jalisco",
        city="Zapopan",
        counterparty="Tienda Ficticia en Línea",
        amount_mxn=Decimal("8500"),
        start_date=date(2026, 9, 15),
    ),
    files=["confirmacion_pedido.pdf", "chat_atencion_clientes.png"],
)

FUERA_DE_ALCANCE = DemoCase(
    id="demo-fuera",
    expected_type="fuera_de_alcance",
    messages=["Mi patrón me despidió sin pagarme el finiquito."],
    facts=CaseFacts(summary="Despido sin finiquito."),
)

CASES = [RENTA, CONSUMIDOR, FUERA_DE_ALCANCE]


def main() -> None:
    """Corre los casos ficticios de punta a punta y aprueba la estrategia automáticamente."""
    from alcora.graph import compile_graph
    from alcora.llm import describe_mode

    print("Modo LLM:", describe_mode())

    graph = compile_graph()
    for case in CASES:
        config: RunnableConfig = {"configurable": {"thread_id": case.id}}
        print(f"\n=== {case.id} ===")
        # Un mensaje por turno, como en el chat, hasta que la entrevista termine.
        for text in case.messages:
            turn: AlcoraState = {"case_id": case.id, "messages": [HumanMessage(content=text)]}
            graph.invoke(turn, config)
            snapshot = graph.get_state(config)
            if snapshot.next or snapshot.values.get("referral"):
                break
            print("Alcora pregunta:", snapshot.values["messages"][-1].content[:100], "…")
        if graph.get_state(config).next == ("aprobacion",):
            print("Estrategia lista; se aprueba automáticamente.")
            graph.invoke(Command(resume={"approved": True}), config)
        values = graph.get_state(config).values
        print("Tipo:", values.get("case_type"), "(esperado:", case.expected_type + ")")
        if values.get("referral"):
            print("Derivación:", values["referral"][:80], "…")
        for d in values.get("deliverables", []):
            print("Entregable:", d.filename)
        for t in values.get("trace", []):
            print(f"  {t.agent:<20} {t.ms:>5} ms")


if __name__ == "__main__":
    main()
