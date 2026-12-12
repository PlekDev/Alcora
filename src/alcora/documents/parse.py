import datetime as dt
import re
import unicodedata
from decimal import Decimal
from operator import itemgetter

MONTHS = [
    "enero",
    "febrero",
    "marzo",
    "abril",
    "mayo",
    "junio",
    "julio",
    "agosto",
    "septiembre",
    "octubre",
    "noviembre",
    "diciembre",
]

LONG = re.compile(
    r"(\d{1,2})\s*(?:°|º|o)?\s+de\s+(" + "|".join(MONTHS) + r"|setiembre)\s+(?:de|del)\s+(\d{4})",
    re.IGNORECASE,
)
NUM = re.compile(r"\b(\d{1,2})/(\d{1,2})/(\d{4}|\d{2})\b")
ISO = re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b")
MONEY = re.compile(r"\$\s?(\d{1,3}(?:,\d{3})+|\d+)(?:\.(\d{2}))?")
PESOS = re.compile(r"\b(\d{1,3}(?:,\d{3})+|\d+)(?:\.(\d{2}))?\s*(?:pesos|mxn)\b", re.IGNORECASE)


def norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s.lower())
    s = "".join(c for c in s if not unicodedata.combining(c))
    return " ".join(s.split())


def _safe(y: int, m: int, d: int) -> dt.date | None:
    try:
        return dt.date(y, m, d)
    except ValueError:
        return None


def dates(s: str) -> list[dt.date]:
    found: list[tuple[int, dt.date]] = []
    for m in LONG.finditer(s):
        name = m.group(2).lower().replace("setiembre", "septiembre")
        d = _safe(int(m.group(3)), MONTHS.index(name) + 1, int(m.group(1)))
        if d:
            found.append((m.start(), d))
    for m in NUM.finditer(s):
        y = int(m.group(3))
        d = _safe(y + 2000 if y < 100 else y, int(m.group(2)), int(m.group(1)))
        if d:
            found.append((m.start(), d))
    for m in ISO.finditer(s):
        d = _safe(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        if d:
            found.append((m.start(), d))
    return [d for _, d in sorted(found, key=itemgetter(0))]


def amounts(s: str) -> list[Decimal]:
    found: list[tuple[int, Decimal]] = []
    seen: set[int] = set()
    for rx in (MONEY, PESOS):
        for m in rx.finditer(s):
            if any(m.start() <= i < m.end() for i in seen):
                continue
            seen.update(range(m.start(), m.end()))
            whole = m.group(1).replace(",", "")
            found.append((m.start(), Decimal(f"{whole}.{m.group(2) or '00'}")))
    return [a for _, a in sorted(found, key=itemgetter(0))]


def fmt_date(d: dt.date) -> str:
    return f"{d.day} de {MONTHS[d.month - 1]} de {d.year}"


def fmt_money(x: Decimal) -> str:
    return f"${x:,.2f}"


UNITS = [
    "cero",
    "uno",
    "dos",
    "tres",
    "cuatro",
    "cinco",
    "seis",
    "siete",
    "ocho",
    "nueve",
    "diez",
    "once",
    "doce",
    "trece",
    "catorce",
    "quince",
    "dieciséis",
    "diecisiete",
    "dieciocho",
    "diecinueve",
    "veinte",
    "veintiuno",
    "veintidós",
    "veintitrés",
    "veinticuatro",
    "veinticinco",
    "veintiséis",
    "veintisiete",
    "veintiocho",
    "veintinueve",
]
TENS = [
    "_",
    "_",
    "_",
    "treinta",
    "cuarenta",
    "cincuenta",
    "sesenta",
    "setenta",
    "ochenta",
    "noventa",
]
HUNDS = [
    "_",
    "ciento",
    "doscientos",
    "trescientos",
    "cuatrocientos",
    "quinientos",
    "seiscientos",
    "setecientos",
    "ochocientos",
    "novecientos",
]


def _short(w: str) -> str:
    if w.endswith("veintiuno"):
        return w[:-9] + "veintiún"
    return w[:-1] if w.endswith("uno") else w


def words(n: int) -> str:
    if n < 30:
        return UNITS[n]
    if n < 100:
        r = n % 10
        return TENS[n // 10] + (f" y {UNITS[r]}" if r else "")
    if n < 1000:
        r = n % 100
        return "cien" if n == 100 else HUNDS[n // 100] + (f" {words(r)}" if r else "")
    if n < 1_000_000:
        k, r = divmod(n, 1000)
        head = "mil" if k == 1 else f"{_short(words(k))} mil"
        return head + (f" {words(r)}" if r else "")
    m, r = divmod(n, 1_000_000)
    head = "un millón" if m == 1 else f"{_short(words(m))} millones"
    return head + (f" {words(r)}" if r else "")


def in_words(x: Decimal) -> str:
    n = int(x)
    cents = int((x - n) * 100)
    w = _short(words(n))
    if n >= 1_000_000 and n % 1_000_000 == 0:
        w += " de"
    unit = "peso" if n == 1 else "pesos"
    return f"{w} {unit} {cents:02d}/100 M.N.".upper()
