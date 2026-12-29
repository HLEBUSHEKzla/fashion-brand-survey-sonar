"""Файли для виробництва: завдання на зразки у Word і матриця в xlsx із формулами."""
import io
import re

from docx import Document
from docx.shared import Cm
from openpyxl import Workbook
from openpyxl.styles import Font
from openpyxl.utils import get_column_letter
from sqlalchemy.orm import Session

from app.modules.collection.application import board, items, trials
from app.modules.collection.domain.cards import CHOICES, ROLES, TEXTS
from app.modules.finance.api import safe
from app.modules.journey.api import project_steps
from app.modules.projects.api import get_context
from app.shared.word import build


def spec_docx(s: Session, project_id: int) -> bytes:
    rows = items.items_of(s, project_id)
    if not rows:
        raise ValueError("Ще немає жодної речі")
    pages = []
    for i in rows:
        card = [[TEXTS[k][0], i.card.get(k) or "ще не вирішено"] for k in TEXTS]
        card.append(["Звідки знаємо склад", CHOICES["material_from"][1].get(i.card.get("material_from"), "зі слів продавця")])
        sizes = {z: n for z, n in (i.numbers.get("sizes") or {}).items() if n}
        blocks = [{"title": "Якою має бути", "table": {"head": ["Що", "Як"], "rows": card}}]
        if sizes:
            blocks.append({"title": "Розміри", "table": {"head": list(sizes), "rows": [list(sizes.values())]}})
        ts = trials.tests_of(s, project_id, i.id)
        if ts:
            blocks.append({"title": "Як перевіримо зразок", "table": {"head": ["Тест", "Поріг", "Обов'язковий"], "rows": [[t.name, t.threshold or "ще не записано", "так" if t.must else ""] for t in ts]}})
        lack = trials_lack(i)
        pages.append({"title": i.name, "note": f"Роль у колекції: {ROLES[i.role]}." + (f" Бракує: {lack}." if lack else ""), "blocks": blocks})
    ask = project_steps(s, project_id)[7].maker_questions
    pages.append({"title": "Запитання до виробника", "blocks": [{"items": ask}]})
    return _with_sketches(build(get_context(s, project_id).name, "Завдання на зразки", pages), sketches(s, project_id), [i.id for i in rows])


def sketches(s: Session, project_id: int) -> dict[int, list]:
    out: dict[int, list] = {}
    for x in board.images_of(s, project_id):
        if x.kind == "sketch" and x.item_id and not x.archived:
            out.setdefault(x.item_id, []).append(board.get_image(s, project_id, x.id))
    return out


def _with_sketches(data: bytes, pics: dict[int, list], ids: list[int]) -> bytes:
    """Начерки стають одразу під назвою речі. Розділи документа йдуть у тому ж порядку, що й речі."""
    if not pics:
        return data
    doc = Document(io.BytesIO(data))
    heads = [p for p in doc.paragraphs if p.style.name == "Heading 1"]
    for head, item in zip(heads, ids):
        after = head
        for x in pics.get(item, []):
            p, note = doc.add_paragraph(), f"\n{x.caption}" if x.caption else ""
            try:
                p.add_run().add_picture(io.BytesIO(x.data), width=Cm(8))
            except Exception:  # Word не читає WebP і пошкоджені файли: хай майстер знає, що начерк є
                note = f"Начерк є на екрані речі, але Word його не показує. {x.caption}".strip()
            p.add_run(re.sub(r"[\x00-\x08\x0b-\x1f]", "", note))
            after._p.addnext(p._p)
            after = p
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def trials_lack(i) -> str:
    return ", ".join(items.lacking(i.card, i.numbers))


def matrix_xlsx(s: Session, project_id: int) -> bytes:
    rows = items.items_of(s, project_id)
    if not rows:
        raise ValueError("Ще немає жодної речі")
    wb = Workbook()
    ws = wb.active
    ws.title = "Матриця"
    names = sorted({z for i in rows for z in (i.numbers.get("sizes") or {})}, key=lambda z: (list(items.base_sizes(s, project_id)) + [z]).index(z))
    head = ["Річ", "Роль", "Матеріал", "Кольори", *names, "Кількість", "Собівартість", "Ціна", "Націнка", "Разом"]
    for c, x in enumerate(head, 1):
        ws.cell(1, c, safe(x)).font = Font(bold=True)
    at = {k: get_column_letter(head.index(k) + 1) for k in head[-5:]}
    for r, i in enumerate(rows, 2):
        sizes = i.numbers.get("sizes") or {}
        a, b = get_column_letter(5), get_column_letter(4 + len(names))
        same = bool(names) and sum(sizes.values()) == (i.numbers.get("quantity") or sum(sizes.values()))
        ws.append([safe(i.name), ROLES[i.role], safe(i.card.get("material", "")), safe(i.card.get("color", "")), *[sizes.get(z, 0) for z in names],
                   f"=SUM({a}{r}:{b}{r})" if same and sizes else i.numbers.get("quantity") or 0, items.best_cost(i) or 0, i.numbers.get("price") or 0,
                   f'=IF({at["Собівартість"]}{r}=0,"",{at["Ціна"]}{r}/{at["Собівартість"]}{r})', f"={at['Кількість']}{r}*{at['Собівартість']}{r}"])
    end, limit = len(rows) + 1, items.budget(s, project_id)
    ws.cell(end + 2, 1, "Разом").font = Font(bold=True)
    ws.cell(end + 2, 2, f"=SUM({at['Разом']}2:{at['Разом']}{end})")
    if limit is not None:
        ws.cell(end + 3, 1, "Бюджет партії")
        ws.cell(end + 3, 2, round(limit, 2))
        ws.cell(end + 4, 1, "Лишається")
        ws.cell(end + 4, 2, f"=B{end + 3}-B{end + 2}")
    for c in range(1, len(head) + 1):
        ws.column_dimensions[get_column_letter(c)].width = 28 if c in (1, 3) else 13
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
