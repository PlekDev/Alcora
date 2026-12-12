import datetime as dt
from decimal import Decimal

from alcora.documents.parse import amounts, dates, fmt_date, fmt_money


def test_dates() -> None:
    s = "Firmado el 25 de septiembre de 2025; pago 01/10/2025 y entrega 2026-09-30."
    assert dates(s) == [dt.date(2025, 9, 25), dt.date(2025, 10, 1), dt.date(2026, 9, 30)]
    assert dates("1° de octubre del 2025") == [dt.date(2025, 10, 1)]
    assert dates("31/02/2025") == []


def test_amounts() -> None:
    assert amounts("depósito de $12,000.00 (doce mil pesos)") == [Decimal("12000.00")]
    assert amounts("total $ 3,499.00 MXN y 500 pesos") == [Decimal("3499.00"), Decimal("500.00")]


def test_format() -> None:
    assert fmt_date(dt.date(2026, 9, 30)) == "30 de septiembre de 2026"
    assert fmt_money(Decimal("12000")) == "$12,000.00"
