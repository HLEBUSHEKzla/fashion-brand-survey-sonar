"""Текст із файлів бази знань. Новий формат додається одним записом у READERS."""
import io
from pathlib import Path

MAX_CHARS = 100_000


def _pdf(data: bytes) -> str:
    from pypdf import PdfReader

    return "\n\n".join((p.extract_text() or "").strip() for p in PdfReader(io.BytesIO(data)).pages)


def _docx(data: bytes) -> str:
    import docx

    d = docx.Document(io.BytesIO(data))
    rows = [" | ".join(c.text for c in r.cells) for t in d.tables for r in t.rows]
    return "\n".join([p.text for p in d.paragraphs] + rows)


def _xlsx(data: bytes) -> str:
    from openpyxl import load_workbook

    out = []
    for ws in load_workbook(io.BytesIO(data), read_only=True, data_only=True):
        out.append(f"## {ws.title}")
        out += [" | ".join("" if v is None else str(v) for v in row) for row in ws.iter_rows(values_only=True) if any(v is not None for v in row)]
    return "\n".join(out)


def _text(data: bytes) -> str:
    return data.decode("utf-8-sig")


READERS = {".pdf": _pdf, ".docx": _docx, ".xlsx": _xlsx, ".md": _text, ".txt": _text, ".csv": _text}


def read_text(filename: str, data: bytes) -> str:
    ext = Path(filename).suffix.lower()
    if ext not in READERS:
        raise ValueError(f"Формати: {', '.join(READERS)}")
    try:
        text = READERS[ext](data).strip()
    except Exception as exc:
        raise ValueError(f"не вдалося прочитати {ext}: {type(exc).__name__}") from exc
    if not text:
        raise ValueError("у файлі немає тексту. Якщо це скан, спершу розпізнайте його")
    return text[:MAX_CHARS]
