# mypy: disable-error-code="no-untyped-call"
import io
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import pymupdf

from alcora.documents import timeline
from alcora.documents.models import Annex, Deliverable, Draft, Event, Fact

NOTICE = (
    "Alcora no sustituye la asesoría de un abogado. Documento generado con ayuda de "
    "inteligencia artificial: revíselo antes de presentarlo."
)
IMAGES = {".png", ".jpg", ".jpeg", ".webp"}
NAVY = (0.106, 0.165, 0.29)
GRAY = (0.33, 0.33, 0.33)


def _stamp(page: pymupdf.Page, label: str) -> None:
    w = page.rect.width
    page.draw_rect(pymupdf.Rect(0, 0, w, 30), color=None, fill=(1, 1, 1))
    page.insert_text((72, 21), label, fontsize=10.5, fontname="tibo", color=NAVY)


def _footer(doc: pymupdf.Document) -> None:
    total = doc.page_count
    for i in range(total):
        page = doc[i]
        n = i + 1
        w, h = page.rect.width, page.rect.height
        page.draw_rect(pymupdf.Rect(0, h - 48, w, h), color=None, fill=(1, 1, 1))
        page.draw_line((72, h - 44), (w - 72, h - 44), color=NAVY, width=0.8)
        size = 7.5
        x = (w - pymupdf.get_text_length(NOTICE, fontname="tiro", fontsize=size)) / 2
        page.insert_text((x, h - 32), NOTICE, fontsize=size, fontname="tiro", color=GRAY)
        num = f"Hoja {n} de {total}"
        x = w - 72 - pymupdf.get_text_length(num, fontname="tiro", fontsize=9.5)
        page.insert_text((x, h - 18), num, fontsize=9.5, fontname="tiro", color=NAVY)


def _annex(doc: pymupdf.Document, a: Annex, path: Path) -> None:
    label = f"Anexo {a.num}: {a.file}"
    if path.suffix.lower() == ".pdf":
        start = doc.page_count
        with pymupdf.open(path) as src:
            doc.insert_pdf(src)
        for i in range(start, doc.page_count):
            _stamp(doc[i], label)
        return
    if path.suffix.lower() in IMAGES:
        page = doc.new_page(width=612, height=792)
        page.insert_image(pymupdf.Rect(72, 40, 540, 735), filename=str(path), keep_proportion=True)
        _stamp(page, label)


def _story_pdf(html: str) -> bytes:
    """Respaldo con PyMuPDF Story cuando WeasyPrint no tiene librerías nativas."""
    buf = io.BytesIO()
    story = pymupdf.Story(html=html)
    writer = pymupdf.DocumentWriter(buf)
    mediabox = pymupdf.Rect(0, 0, 612, 792)
    where = pymupdf.Rect(62, 56, 550, 730)
    more = True
    while more:
        dev = writer.begin_page(mediabox)
        more, _ = story.place(where)
        story.draw(dev, pymupdf.Identity)
        writer.end_page()
    writer.close()
    return buf.getvalue()


def _html_to_pdf(html: str) -> bytes:
    try:
        from weasyprint import HTML

        return bytes(HTML(string=html).write_pdf())
    except OSError:
        return _story_pdf(html)


def build(d: Draft, annexes: list[Annex], files: dict[str, Path], out: Path) -> Path:
    out.mkdir(parents=True, exist_ok=True)
    if d.fmt == "text":
        dest = out / f"{d.kind}.txt"
        dest.write_text(d.body, encoding="utf-8")
        return dest
    dest = out / f"{d.kind}.pdf"
    with pymupdf.open(stream=_html_to_pdf(d.body), filetype="pdf") as doc:
        for a in annexes:
            if a.file in files:
                _annex(doc, a, files[a.file])
        _footer(doc)
        doc.save(dest, garbage=3, deflate=True)
    return dest


def deliver(state: Mapping[str, Any]) -> dict[str, Any]:
    facts = [Fact.model_validate(f) for f in state.get("evidence", [])]
    events = [Event.model_validate(e) for e in state.get("timeline", [])]
    drafts = [Draft.model_validate(d) for d in state.get("drafts", [])]
    annexes = timeline.annexes(facts, events)
    files = {Path(p).name: Path(p) for p in state.get("files", [])}
    out = Path(state.get("out_dir") or f"data/uploads/{state.get('case_id', 'demo')}/entregables")
    return {
        "deliverables": [
            Deliverable(name=d.title, kind=d.kind, path=str(build(d, annexes, files, out)))
            for d in drafts
        ]
    }
