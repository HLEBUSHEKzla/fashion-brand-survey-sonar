"""Платформа складається з рішень третьої зустрічі сама. Коли є мінімум, вона замінює чернетку ДНК і стає базою знань."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.brandbook.domain.promises import split_words
from app.modules.brandbook.infrastructure.models import PlatformRow
from app.modules.journey.api import current_decisions, lines, sheet, sheet_view
from app.modules.knowledge.api import add_document
from app.modules.projects.api import set_platform
from app.shared.db import SessionLocal
from app.shared.events import subscribe

TITLE = "Платформа бренду"
SLOTS = [("proposition", "Чому саме ми"), ("positioning", "Позиціонування"), ("final_mission", "Місія і бачення"), ("character", "Характер"), ("summary", "Коротко про нас")]
SHEETS = ("values", "voice", "touch")


def agreed(s: Session, project_id: int) -> dict:
    return {d.slot: d for d in current_decisions(s, project_id) if d.outcome == "agreed"}


def touch_names(s: Session, project_id: int) -> dict[str, str]:
    return next((f["options"] for f in sheet_view(s, project_id, "touch")["fields"] if f["id"] == "touchpoint"), {})


def rules(s: Session, project_id: int) -> list[dict]:
    """Правила, з якими звіряють тексти й речі. У кожного є місце, звідки воно взялося."""
    dec, voice, spots = agreed(s, project_id), sheet(s, project_id, "voice"), touch_names(s, project_id)
    out = []
    add = lambda text, source, kind: out.append({"id": f"R{len(out) + 1}", "text": text.strip(), "source": source, "kind": kind}) if text and text.strip() else None  # noqa: E731
    for x in lines(dec["limits"].statement) if "limits" in dec else []:
        add(x, "межі", "limit")
    for v in sheet(s, project_id, "values"):
        if v.get("name"):
            add(f"Цінність «{v['name']}»" + (f": {v['action']}" if v.get("action") else ""), "цінності", "value")
    add(f"Тон: {voice['tone']}" if voice.get("tone") else "", "як ми говоримо", "tone")
    add(f"Слова «так»: {voice['yes_words']}" if voice.get("yes_words") else "", "як ми говоримо", "words")
    add(f"Слова «ні»: {voice['no_words']}" if voice.get("no_words") else "", "як ми говоримо", "no_words")
    for t in sheet(s, project_id, "touch"):
        if t.get("rule"):
            add(t["rule"], f"правила дотику: {spots.get(t.get('touchpoint'), 'усюди')}", "touch")
    for slot, title in SLOTS:
        if slot in dec:
            add(f"{title}: {dec[slot].statement}", title.lower(), "platform")
    return out


def no_words(s: Session, project_id: int) -> list[str]:
    return split_words(sheet(s, project_id, "voice").get("no_words", ""))


def compose(s: Session, project_id: int) -> str:
    dec, voice, spots = agreed(s, project_id), sheet(s, project_id, "voice"), touch_names(s, project_id)
    part = lambda title, body: f"{title}\n{body.strip()}" if body and body.strip() else ""  # noqa: E731
    values = "\n".join(f"- {v['name']}: {v.get('action') or 'дії ще немає'}" for v in sheet(s, project_id, "values") if v.get("name"))
    touch = "\n".join(f"- {spots.get(t.get('touchpoint'), 'усюди')}: {t['rule']}" for t in sheet(s, project_id, "touch") if t.get("rule"))
    say = "\n".join(f"{name}: {voice[k]}" for k, name in (("tone", "Тон"), ("yes_words", "Слова «так»"), ("no_words", "Слова «ні»"), ("samples", "Приклади"), ("crisis", "Відповідь на критику")) if voice.get(k))
    text = [part(title, dec[slot].statement) for slot, title in SLOTS if slot in dec]
    for slot, title in (("audience", "Для кого"), ("limits", "Чого ніколи не робимо")):
        if slot in dec:
            text.append(part(title, dec[slot].statement))
    return "\n\n".join(x for x in [*text, part("Цінності й дії", values), part("Як ми говоримо", say), part("Правила дотику", touch)] if x)


def ready(s: Session, project_id: int) -> bool:
    """Той самий мінімум, що й на кроці: чому саме ми, цінності з діями, тон."""
    acted = [v for v in sheet(s, project_id, "values") if v.get("name") and v.get("action")]
    return "proposition" in agreed(s, project_id) and len(acted) >= 3 and bool(sheet(s, project_id, "voice").get("tone"))


def versions(s: Session, project_id: int) -> list[PlatformRow]:
    return list(s.scalars(select(PlatformRow).where(PlatformRow.project_id == project_id).order_by(PlatformRow.version.desc())))


def refresh(s: Session, project_id: int) -> PlatformRow | None:
    """Нова версія лише тоді, коли змінився зміст."""
    old = versions(s, project_id)
    if not old and not ready(s, project_id):
        return None
    text = compose(s, project_id)
    if old and old[0].text == text:
        return old[0]
    row = PlatformRow(project_id=project_id, version=old[0].version + 1 if old else 1, text=text)
    s.add(row)
    s.commit()
    set_platform(s, project_id, text)
    add_document(s, project_id, TITLE, text)
    return row


def _on_decision(payload: dict) -> None:
    if payload["slot"] in {"limits", "audience", *(k for k, _ in SLOTS)}:
        with SessionLocal() as s:
            refresh(s, payload["project_id"])


def _on_sheet(payload: dict) -> None:
    if payload["key"] in SHEETS:
        with SessionLocal() as s:
            refresh(s, payload["project_id"])


subscribe("JourneyDecided", _on_decision)
subscribe("JourneySheetChanged", _on_sheet)
