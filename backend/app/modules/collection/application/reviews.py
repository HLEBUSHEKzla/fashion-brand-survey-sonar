"""Відгуки покупців поруч із тим, що ми обіцяли. Імена, телефони й адреси прибираємо до запису."""
import re

from sqlalchemy.orm import Session

from app.modules.ingestion.api import Anonymizer
from app.modules.journey.api import current_decisions, put_sheet, sheet
from app.shared.db import SessionLocal
from app.shared.events import subscribe

KEY = "reviews"
PROMISES = (("proposition", "Чому саме ми"), ("positioning", "Позиціонування"), ("returns", "Обмін і повернення"))


def clean(rows: list[dict]) -> list[dict]:
    hide = Anonymizer()
    return [{k: hide(str(v)) for k, v in r.items() if v} for r in rows if str(r.get("text") or "").strip()]


def texts_of(s: Session, project_id: int) -> list[str]:
    return [r["text"] for r in sheet(s, project_id, KEY) if r.get("text")]


def promises(s: Session, project_id: int) -> list[dict]:
    """Наші слова: рішення платформи й дії за цінностями. Звірити їх із відгуками має команда."""
    said = {d.slot: d.statement for d in current_decisions(s, project_id) if d.outcome == "agreed"}
    return ([{"title": title, "text": said[slot]} for slot, title in PROMISES if said.get(slot)]
            + [{"title": f"Цінність «{v['name']}»", "text": v["action"]} for v in sheet(s, project_id, "values") if v.get("name") and v.get("action")])


def view(s: Session, project_id: int) -> dict:
    return {"reviews": sheet(s, project_id, KEY), "promises": promises(s, project_id)}


def add(s: Session, project_id: int, text: str, about: str, user_id: int) -> int:
    """Можна вставити одразу кілька: відгуки розділяє порожній рядок."""
    new = [{"text": x.strip()[:2000], "about": about.strip()[:120]} for x in re.split(r"\n\s*\n", text) if x.strip()]
    if not new:
        raise ValueError("Вставте хоча б один відгук")
    put_sheet(s, project_id, KEY, [*sheet(s, project_id, KEY), *clean(new)], user_id)
    return len(new)


def remove(s: Session, project_id: int, at: int, user_id: int) -> None:
    rows = list(sheet(s, project_id, KEY))
    if not 0 <= at < len(rows):
        raise KeyError(at)
    rows.pop(at)
    put_sheet(s, project_id, KEY, rows, user_id)


def _on_sheet(payload: dict) -> None:
    """Таблицю можна заповнити й напряму, тож особисте прибираємо і там."""
    if payload["key"] == KEY:
        with SessionLocal() as s:
            rows = sheet(s, payload["project_id"], KEY)
            if (safe := clean(rows)) != rows:
                put_sheet(s, payload["project_id"], KEY, safe, None)


subscribe("JourneySheetChanged", _on_sheet)
