"""Назви: списки засновників, перевірки з датою, відбір із рівними вагами, що почули люди."""
import re
from collections import Counter

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.brandbook.domain.naming import CHECKS, RESULTS, classes_in, done, words_in
from app.modules.brandbook.infrastructure.models import NameRow
from app.modules.competitors.api import listing as competitors
from app.modules.journey.api import all_packs, by_slot, may_see, pack_ids, participants, project_steps, sheet, values_of
from app.modules.methods.api import association_match, equal_weights, name_similarity
from app.shared.db import SessionLocal, utcnow
from app.shared.events import subscribe

STATUSES = {"idea": "варіант", "out": "викреслено", "final": "у фіналі", "main": "основна", "spare": "запасна"}
LIMIT = 60


def rows_of(s: Session, project_id: int) -> list[NameRow]:
    return list(s.scalars(select(NameRow).where(NameRow.project_id == project_id).order_by(NameRow.id)))


def _find(s: Session, project_id: int, name_id: int) -> NameRow:
    row = s.get(NameRow, name_id)
    if row is None or row.project_id != project_id:
        raise KeyError(name_id)
    return row


def add(s: Session, project_id: int, name: str, meaning: str = "", user_id: int | None = None) -> NameRow:
    name = re.sub(r"\s+", " ", name).strip()[:80]
    if not name:
        raise ValueError("Напишіть назву")
    known = rows_of(s, project_id)
    row = next((r for r in known if r.name.lower() == name.lower()), None)
    if row is None:
        if len(known) >= LIMIT:
            raise ValueError(f"Уже {LIMIT} назв. Викресліть те, що точно не підходить")
        row = NameRow(project_id=project_id, name=name, meaning=meaning.strip(), authors=[], status="idea", checks={}, heard=[], scores={})
        s.add(row)
    elif meaning.strip() and meaning.strip() not in row.meaning:
        row.meaning = f"{row.meaning}\n{meaning.strip()}".strip()
    if user_id and user_id not in row.authors:
        row.authors = [*row.authors, user_id]
    s.commit()
    return row


def bring_lists(s: Session, project_id: int) -> int:
    """Списки засновників стають спільними одночасно: коли надіслали всі або зустріч уже почалась."""
    before = len(rows_of(s, project_id))
    for a in values_of(s, project_id, "q4.1"):
        for x in a["value"] if isinstance(a["value"], list) else []:
            if (x.get("name") or "").strip():
                add(s, project_id, x["name"], x.get("meaning") or x.get("why") or "", a["user_id"])
    return len(rows_of(s, project_id)) - before


def needed_classes(s: Session, project_id: int) -> set[int]:
    packs = all_packs()
    return set().union(*(classes_in(packs[i].classes) for i in pack_ids(s, project_id)), set())


def intended(s: Session, project_id: int, viewer_id: int | None = None) -> list[str]:
    """Слова, які мають спадати на думку: їх засновники записали на кроці платформи. З viewer_id — ті, що вже видно цій людині."""
    out = []
    for a in values_of(s, project_id, "q3.3", viewer_id=viewer_id):
        value = a["value"] if isinstance(a["value"], list) else words_in(a["text"])
        out += [str(v.get("text") or v.get("name") or "") if isinstance(v, dict) else str(v) for v in value]
    return list(dict.fromkeys(w.strip().lower() for w in out if w.strip()))


def update(s: Session, project_id: int, name_id: int, patch: dict) -> NameRow:
    row = _find(s, project_id, name_id)
    if "status" in patch:
        if patch["status"] not in STATUSES:
            raise ValueError("Невідома позначка назви")
        if patch["status"] in ("main", "spare"):
            for r in rows_of(s, project_id):  # основна й запасна лише по одній
                if r.status == patch["status"] and r.id != row.id:
                    r.status = "final"
        row.status = patch["status"]
    if "meaning" in patch:
        row.meaning = patch["meaning"].strip()
    s.commit()
    return row


def check(s: Session, project_id: int, name_id: int, kind: str, result: str, note: str = "", classes: str = "") -> NameRow:
    row = _find(s, project_id, name_id)
    if kind not in CHECKS:
        raise ValueError("Такої перевірки немає")
    if result and result not in RESULTS:
        raise ValueError("Результат перевірки: чисто, є схоже або зайнято")
    checks = {k: v for k, v in row.checks.items() if k != kind}
    if result:
        checks[kind] = {"result": result, "note": note.strip(), "classes": sorted(classes_in(classes)), "at": utcnow().date().isoformat()}
    row.checks = checks
    s.commit()
    return row


def hear(s: Session, project_id: int, name_id: int, who: str, words: str) -> NameRow:
    """Що спало на думку людині, яка не знає задуму. Одна людина — один запис."""
    row = _find(s, project_id, name_id)
    said = words_in(words)
    if not said:
        raise ValueError("Запишіть хоча б одне слово, яке спало людині на думку")
    who = who.strip()[:40] or f"людина {len(row.heard) + 1}"
    row.heard = [h for h in row.heard if h["who"] != who] + [{"who": who, "words": said}]
    s.commit()
    return row


def score(s: Session, project_id: int, name_id: int, user_id: int, points: dict[str, int]) -> NameRow:
    row = _find(s, project_id, name_id)
    if any(not 1 <= int(v) <= 5 for v in points.values()):
        raise ValueError("Оцінка від 1 до 5")
    row.scores = {**row.scores, str(user_id): {k: int(v) for k, v in points.items()}}
    s.commit()
    return row


def choice(s: Session, project_id: int, rows: list[NameRow]) -> dict | None:
    """Рівні ваги: сума балів і чи встояв би переможець без одного критерію."""
    criteria = [c["name"] for c in sheet(s, project_id, "criteria") if c.get("name")]
    table = {}
    for r in rows:
        given = [v for v in r.scores.values() if set(criteria) <= set(v)]
        if criteria and given:
            table[r.name] = {c: sum(v[c] for v in given) / len(given) for c in criteria}
    if len(table) < 2:
        return None
    return {**equal_weights(table), "criteria": criteria}


def remove(s: Session, project_id: int, name_id: int) -> None:
    s.delete(_find(s, project_id, name_id))
    s.commit()


def out(r: NameRow, people: dict[int, str], want: list[str], others: list[str], classes: set[int], viewer_id: int | None = None) -> dict:
    similar = sorted(({"name": o, **name_similarity(r.name, o)} for o in others if o.lower() != r.name.lower()), key=lambda x: -x["score"])
    heard = Counter(w for h in r.heard for w in dict.fromkeys(h["words"]))
    checked = set((r.checks.get("exact") or {}).get("classes", []))
    return {"id": r.id, "name": r.name, "meaning": r.meaning, "status": r.status, "status_label": STATUSES[r.status], "authors": [people.get(u, "") for u in r.authors if u in people],
            "checks": r.checks, "missing_classes": sorted(classes - checked) if done(r.checks, "exact") else [], "my_scores": r.scores.get(str(viewer_id), {}), "scored": len(r.scores),
            "similar": [{"name": x["name"], "score": round(x["score"], 2)} for x in similar if x["check"]][:3], "heard": r.heard,
            "top_words": [{"word": w, "people": n} for w, n in heard.most_common(5)], "match": association_match(want, [h["words"] for h in r.heard])}


def _open_to(s: Session, project_id: int, rows: list[NameRow], viewer_id: int | None) -> list[NameRow]:
    """Зустріч могли почати без когось. Поки ця людина не надіслала свого списку, назв із чужих списків вона не бачить."""
    if viewer_id is None or may_see(s, project_id, project_steps(s, project_id)[4], viewer_id):
        return rows
    theirs = {(x.get("name") or "").strip().lower() for a in values_of(s, project_id, "q4.1", private=True) if a["user_id"] != viewer_id and isinstance(a["value"], list) for x in a["value"]}
    return [r for r in rows if r.status in ("main", "spare") or viewer_id in r.authors or r.name.lower() not in theirs]


def listing(s: Session, project_id: int, viewer_id: int | None = None) -> dict:
    """Чужих оцінок не показуємо: видно власні, скільки людей оцінило і спільний підсумок, коли оцінили всі."""
    rows = _open_to(s, project_id, rows_of(s, project_id), viewer_id)
    people = {p["user_id"]: p["name"] for p in participants(s, project_id)}
    others = [c["name"] for c in competitors(s, project_id)]
    want, classes = intended(s, project_id, viewer_id), needed_classes(s, project_id)
    live = [r for r in rows if r.status != "out"]
    return {"names": [out(r, people, want, others, classes, viewer_id) for r in rows], "intended": want, "classes": sorted(classes), "checks": CHECKS, "results": RESULTS,
            "statuses": STATUSES, "choice": choice(s, project_id, live) if all(set(map(str, people)) <= set(r.scores) for r in live if r.scores) else None,
            "criteria": [c["name"] for c in sheet(s, project_id, "criteria") if c.get("name")]}


def chosen(rows: list[NameRow]) -> NameRow | None:
    return next((r for r in rows if r.status == "main"), None)


def _on_answers(payload: dict) -> None:
    if payload["step"] != 4:
        return
    with SessionLocal() as s:
        sent = {a["user_id"] for a in values_of(s, payload["project_id"], "q4.1")}
        if all(p["user_id"] in sent for p in participants(s, payload["project_id"])):
            bring_lists(s, payload["project_id"])


def _on_meeting(payload: dict) -> None:
    if payload["step"] == 4:
        with SessionLocal() as s:
            bring_lists(s, payload["project_id"])


def _on_decision(payload: dict) -> None:
    """Рішення про назву записують словами. Першу згадану назву вважаємо основною, другу запасною."""
    if payload["slot"] != "name" or payload["outcome"] != "agreed":
        return
    with SessionLocal() as s:
        pid = payload["project_id"]
        d, rows = by_slot(s, pid, "name"), rows_of(s, pid)
        if d is None or chosen(rows):
            return
        low = d.statement.lower()
        spots = sorted((m.start(), r.id) for r in rows if (m := re.search(rf"(?<!\w){re.escape(r.name.lower())}(?!\w)", low)))
        for (_, name_id), status in zip(spots, ("main", "spare")):
            update(s, pid, name_id, {"status": status})


subscribe("JourneyAnswersSent", _on_answers)
subscribe("MeetingStarting", _on_meeting)
subscribe("JourneyDecided", _on_decision)
