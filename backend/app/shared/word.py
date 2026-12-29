"""Прості документи Word: заголовки, абзаци, переліки, таблиці. Зміст готують модулі, тут лише вигляд."""
import io
import re

from docx import Document
from docx.shared import Pt, RGBColor

_BAD = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")


def _clean(x) -> str:
    return _BAD.sub("", "" if x is None else str(x))


def build(title: str, subtitle: str, pages: list[dict]) -> bytes:
    """pages: [{"title", "note", "blocks": [{"title", "text", "note", "items": [...], "table": {"head": [...], "rows": [[...]]}}]}]"""
    doc = Document()
    doc.styles["Normal"].font.name, doc.styles["Normal"].font.size = "Calibri", Pt(11)
    doc.add_heading(_clean(title), 0)
    if subtitle:
        doc.add_paragraph(_clean(subtitle))
    for page in pages:
        doc.add_heading(_clean(page["title"]), 1)
        if page.get("note"):
            _small(doc, page["note"])
        for b in page["blocks"]:
            if b.get("title"):
                doc.add_heading(_clean(b["title"]), 2)
            for line in _clean(b.get("text")).split("\n"):
                if line.strip():
                    doc.add_paragraph(line.strip().removeprefix("- "), style="List Bullet" if line.strip().startswith("- ") else None)
            for x in b.get("items") or []:
                doc.add_paragraph(_clean(x), style="List Bullet")
            if (t := b.get("table")) and t["rows"]:
                grid = doc.add_table(rows=1, cols=len(t["head"]))
                grid.style = "Light Grid Accent 1"
                for cell, x in zip(grid.rows[0].cells, t["head"]):
                    cell.text = _clean(x)
                for row in t["rows"]:
                    for cell, x in zip(grid.add_row().cells, row):
                        cell.text = _clean(x)
                doc.add_paragraph()
            if b.get("note"):
                _small(doc, b["note"])
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def _small(doc, text: str) -> None:
    run = doc.add_paragraph().add_run(_clean(text))
    run.italic, run.font.size, run.font.color.rgb = True, Pt(9), RGBColor(0x66, 0x66, 0x66)
