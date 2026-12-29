"""Наявні документи команди: Сонар показує, на які запитання вони вже відповідають, автор підтверджує."""
import io

from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.modules.journey.application import answers
from app.modules.llm.api import documents_block, get_gateway
from app.modules.methods.api import is_verbatim
from app.shared.prompts import load_prompt

MAX_CHARS = 60_000


class Match(BaseModel):
    question_id: str
    quote: str = Field(description="дослівний уривок документа")


class MaterialsOut(BaseModel):
    matches: list[Match]


def read(filename: str, data: bytes) -> str:
    kind = filename.lower().rsplit(".", 1)[-1]
    try:
        if kind == "pdf":
            from pypdf import PdfReader

            text = "\n\n".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(data)).pages)
        elif kind == "docx":
            from docx import Document

            doc = Document(io.BytesIO(data))
            text = "\n".join([p.text for p in doc.paragraphs] + [" | ".join(c.text for c in r.cells) for t in doc.tables for r in t.rows])
        elif kind in ("md", "txt"):
            text = data.decode("utf-8-sig")
        else:
            raise ValueError("Підходять файли docx, pdf, md і txt")
    except ValueError:
        raise
    except Exception:
        raise ValueError("Файл не вдалося прочитати. Можливо, він пошкоджений або захищений паролем")
    if not text.strip():
        raise ValueError("У файлі немає тексту. Якщо це скан, спершу розпізнайте його")
    return text[:MAX_CHARS]


def suggest(s: Session, project_id: int, n: int, user_id: int, filename: str, data: bytes) -> list[dict]:
    step, text = answers.step_of(s, project_id, n), read(filename, data)
    asked = [q for q in step.questions if q.kind in ("text", "list") and not q.private and not q.host]
    listing = "\n".join(f'<question id="{q.id}">{q.text}</question>' for q in asked)
    system, _ = load_prompt("journey", "materials")
    user = f"<questions>\n{listing}\n</questions>\n{documents_block([{'id': 1, 'text': text}])}\nПоверни знайдені відповіді."
    res = get_gateway().run(task="journey.materials", system=system, user=user, schema=MaterialsOut, effort="low", max_tokens=6000, project_id=project_id)
    known, mine = {q.id: q for q in asked}, {a.question_id: a for a in answers.rows_of(s, project_id, n, user_id)}
    out = []
    for m in res.parsed.matches:
        if m.question_id in known and is_verbatim(m.quote, text, case_sensitive=False) and m.question_id not in {x["question_id"] for x in out}:
            had = mine.get(m.question_id)
            out.append({"question_id": m.question_id, "question": known[m.question_id].text, "quote": m.quote.strip(), "answered": bool(had and had.text.strip())})
    return out
