from operator import attrgetter

from alcora.documents.models import Annex, Event, Fact
from alcora.documents.parse import norm


def build(facts: list[Fact]) -> list[Event]:
    groups: dict[tuple[object, ...], Event] = {}
    for f in facts:
        if f.date is None:
            continue
        key = (f.date, f.amount) if f.amount is not None else (f.date, norm(f.text))
        if key in groups:
            groups[key].evidence_ids.append(f.id)
            # Una fuente verificada que coincide en fecha y monto confirma al evento.
            groups[key].verified = groups[key].verified or f.verified
        else:
            groups[key] = Event(
                date=f.date,
                text=f.text,
                amount=f.amount,
                evidence_ids=[f.id],
                verified=f.verified,
            )
    return sorted(groups.values(), key=attrgetter("date"))


def annexes(facts: list[Fact], events: list[Event]) -> list[Annex]:
    by_id = {f.id: f.file for f in facts}
    order: list[str] = []
    for e in events:
        for i in e.evidence_ids:
            if by_id[i] not in order:
                order.append(by_id[i])
    for f in facts:
        if f.file not in order:
            order.append(f.file)
    return [Annex(num=n, file=f) for n, f in enumerate(order, 1)]
