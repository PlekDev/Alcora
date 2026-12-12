import datetime as dt
from decimal import Decimal

from alcora.documents.models import Fact
from alcora.documents.timeline import annexes, build


def _fact(i: str, file: str, d: dt.date | None, amount: str | None = None) -> Fact:
    return Fact(
        id=i,
        file=file,
        quote="q",
        text=f"hecho {i}",
        date=d,
        amount=Decimal(amount) if amount else None,
    )


def test_order_and_merge() -> None:
    facts = [
        _fact("a", "chat.png", dt.date(2026, 10, 15)),
        _fact("b", "contrato.pdf", dt.date(2025, 9, 25), "15000"),
        _fact("c", "comprobante.png", dt.date(2025, 9, 25), "15000"),
        _fact("d", "contrato.pdf", None),
    ]
    events = build(facts)
    assert [e.date for e in events] == [dt.date(2025, 9, 25), dt.date(2026, 10, 15)]
    assert events[0].evidence_ids == ["b", "c"]
    nums = {a.file: a.num for a in annexes(facts, events)}
    assert nums == {"contrato.pdf": 1, "comprobante.png": 2, "chat.png": 3}


def test_image_fact_confirmed_by_pdf() -> None:
    img = _fact("i", "comprobante.png", dt.date(2025, 9, 25), "15000").model_copy(
        update={"verified": False}
    )
    assert not build([img])[0].verified
    assert build([img, _fact("p", "contrato.pdf", dt.date(2025, 9, 25), "15000")])[0].verified
