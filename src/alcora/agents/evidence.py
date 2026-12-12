# mypy: disable-error-code="no-untyped-call"
import base64
import re
from collections.abc import Callable, Mapping
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import pymupdf
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage
from pydantic import BaseModel

from alcora.documents import imaging, timeline
from alcora.documents.llmjson import ask
from alcora.documents.models import Fact
from alcora.documents.parse import amounts, dates, norm

PROMPT = Path(__file__).parents[1] / "prompts" / "evidence.md"
IMAGES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp"}


class Item(BaseModel):
    cita: str
    descripcion: str


class Found(BaseModel):
    hechos: list[Item]


class Unit(BaseModel):
    file: str
    page: int | None
    text: str | None = None
    image: str | None = None
    mime: str = "image/png"
    low_quality: bool = False


def units(path: str) -> list[Unit]:
    p = Path(path)
    ext = p.suffix.lower()
    if ext in IMAGES:
        prep = imaging.prepare(p.read_bytes())
        data = base64.b64encode(prep.png).decode()
        return [Unit(file=p.name, page=None, image=data, low_quality=prep.low_quality)]
    if ext != ".pdf":
        return []
    out = []
    with pymupdf.open(p) as doc:
        for n, page in enumerate(doc, 1):
            text = page.get_text().strip()
            if text:
                out.append(Unit(file=p.name, page=n, text=text))
            else:
                prep = imaging.prepare(page.get_pixmap(dpi=200).tobytes("png"))
                png = base64.b64encode(prep.png).decode()
                out.append(Unit(file=p.name, page=n, image=png, low_quality=prep.low_quality))
    return out


def _msgs(u: Unit) -> list[BaseMessage]:
    head = f"Archivo: {u.file}" + (f", página {u.page}" if u.page else "")
    if u.low_quality:
        head += (
            "\nAviso: la imagen tiene baja calidad. Extrae solo lo que leas con total claridad; "
            "si un dato (fecha, monto, nombre) no se lee completo, omite ese hecho."
        )
    if u.text is not None:
        body: str | list[str | dict[str, Any]] = f"{head}\n\n{u.text}"
    else:
        body = [
            {"type": "text", "text": head},
            {"type": "image_url", "image_url": {"url": f"data:{u.mime};base64,{u.image}"}},
        ]
    return [SystemMessage(content=PROMPT.read_text(encoding="utf-8")), HumanMessage(content=body)]


def words(s: str) -> list[str]:
    return re.findall(r"\w+", norm(s))


def confirmed(quote: str, ocr_text: str | None) -> bool:
    """La lectura del OCR coincide con la cita del modelo: palabras, fechas y montos."""
    if not ocr_text:
        return False
    qw, ow = words(quote), set(words(ocr_text))
    if not qw or sum(w in ow for w in qw) / len(qw) < 0.85:
        return False
    return set(dates(quote)) <= set(dates(ocr_text)) and set(amounts(quote)) <= set(
        amounts(ocr_text)
    )


def read(u: Unit, llm: BaseChatModel) -> list[Fact]:
    found = ask(llm, _msgs(u), Found)
    src = norm(u.text) if u.text is not None else None
    # En imágenes no hay texto contra el que comparar: una segunda lectura (OCR) la confirma.
    scan = imaging.ocr(base64.b64decode(u.image)) if src is None and u.image else None
    facts = []
    for i, h in enumerate(found.hechos, 1):
        if src is not None and norm(h.cita) not in src:
            continue
        ds, ms = dates(h.cita), amounts(h.cita)
        text = h.descripcion
        # La descripción no puede traer fechas ni montos que la cita no tenga.
        if not set(dates(text)) <= set(ds) or not set(amounts(text)) <= set(ms):
            text = h.cita
        facts.append(
            Fact(
                id=f"{u.file}:{u.page or 0}:{i}",
                file=u.file,
                page=u.page,
                quote=h.cita,
                text=text,
                date=ds[0] if ds else None,
                amount=ms[0] if ms else None,
                verified=True if src is not None else confirmed(h.cita, scan),
            )
        )
    return facts


def _chunks(text: str) -> list[str]:
    """Divide texto de PDF en enunciados o párrafos breves para extracción sin LLM."""
    cleaned = re.sub(r"[ \t]*\n[ \t]*", " ", text)
    parts = [p.strip() for p in re.split(r"(?<=[.!?])\s+|\s{2,}", cleaned) if p.strip()]
    return parts


def read_offline(u: Unit) -> list[Fact]:
    """Extracción determinista en Python usando `parse.dates` y `parse.amounts`."""
    raw = u.text
    from_ocr = False
    if raw is None and u.image:
        raw = imaging.ocr(base64.b64decode(u.image))
        from_ocr = True
    if not raw:
        return []
    facts: list[Fact] = []
    for chunk in _chunks(raw):
        ds, ms = dates(chunk), amounts(chunk)
        if not ds and not ms:
            continue
        idx = len(facts) + 1
        facts.append(
            Fact(
                id=f"{u.file}:{u.page or 0}:{idx}",
                file=u.file,
                page=u.page,
                quote=chunk,
                text=chunk,
                date=ds[0] if ds else None,
                amount=ms[0] if ms else None,
                verified=not from_ocr,
            )
        )
    return facts


def extract(paths: list[str], llm: BaseChatModel | None) -> list[Fact]:
    todo = [u for p in paths for u in units(p)]
    if llm is None:
        return [f for u in todo for f in read_offline(u)]

    def run(u: Unit) -> list[Fact]:
        return read(u, llm)

    with ThreadPoolExecutor(max_workers=4) as pool:
        return [f for fs in pool.map(run, todo) for f in fs]


def make_node(llm: BaseChatModel | None) -> Callable[[Mapping[str, Any]], dict[str, Any]]:
    def evidence(state: Mapping[str, Any]) -> dict[str, Any]:
        facts = extract(list(state.get("files", [])), llm)
        return {"evidence": facts, "timeline": timeline.build(facts)}

    return evidence
