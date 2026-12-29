"""Книга бренду складається з рішень зустрічей. Окремо її не пишуть. Чого ще немає, видно у змісті: після якого кроку з'явиться і про що."""
import io

from docx import Document
from docx.image.exceptions import UnrecognizedImageError
from docx.shared import Cm
from sqlalchemy.orm import Session

from app.modules.brandbook.application import drafts, names, platform
from app.modules.brandbook.domain.naming import CHECKS, RESULTS
from app.modules.journey.api import current_decisions, decision_out, deeper_said, history, participants, project_steps, put_aside, sheet, sheet_view, waiting
from app.modules.projects.api import get_context
from app.shared.events import collect
from app.shared.word import build

PAGES = {"idea": "Хто ми", "people": "Для кого", "platform": "Платформа", "name": "Ім'я і вигляд", "money": "Гроші", "collection": "Колекція", "batch": "Зразки і партія",
         "launch": "Запуск", "lessons": "Чого навчились", "aside": "Що лишили як є"}
# Одна книга, різні читачі. skip — блоки, які цьому читачеві ні до чого
VIEWS = {
    "all": {"title": "Уся книга", "pages": list(PAGES), "skip": set()},
    "designer": {"title": "Для дизайнера", "pages": ["idea", "people", "platform", "name", "collection"], "skip": {"ownership", "path", "numbers", "item_numbers", "deeper"}},
    "lawyer": {"title": "Для юриста", "pages": ["name"], "skip": {"brief", "name_criteria", "name_short", "name_final", "deeper"}},
    "maker": {"title": "Для виробництва", "pages": ["collection", "batch"], "skip": {"moodboard", "item_numbers", "money_again", "frozen", "depth", "fit", "concept", "deeper"}},
    "investor": {"title": "Для інвестора", "pages": ["idea", "people", "platform", "money", "collection", "batch"], "skip": {"stop", "tests", "deeper"}},
}
WE = {"ground": "we_decided", "ground_label": "ми вирішили"}
PEOPLE = {"ground": "people_said", "ground_label": "люди сказали"}
GUESS = {"ground": "assumption", "ground_label": "поки припущення"}
THOUGHT = {"ground": "assumption", "ground_label": "думка, ще не рішення"}
PICTURE = Cm(7)


def _table(s: Session, project_id: int, key: str) -> dict | None:
    """Таблиця кроку словами, без порожніх стовпчиків."""
    view = sheet_view(s, project_id, key)
    label = lambda f, v: f["options"].get(v, v) if f["kind"] == "choice" else ("так" if v is True else f"{v:g}" if isinstance(v, float) else v)  # noqa: E731
    if view["rows"]:
        rows = [r for r in view["data"] if len(r) > 1 or not view["preset"]]
        used = [f for f in view["fields"] if any(r.get(f["id"]) for r in rows)]
        return {"head": [f["label"] for f in used], "rows": [[label(f, r.get(f["id"], "")) for f in used] for r in rows]} if rows and used else None
    rows = [[f["label"], label(f, view["data"][f["id"]])] for f in view["fields"] if view["data"].get(f["id"])]
    return {"head": ["Що", "Як вирішили"], "rows": rows} if rows else None


def _sheet_block(s: Session, project_id: int, key: str, title: str = "", block: str = "") -> list[dict]:
    t = _table(s, project_id, key)
    return [{"key": block or key, "title": title or sheet_view(s, project_id, key)["title"], "table": t, **WE}] if t else []


def prism(s: Session, project_id: int) -> list[dict]:
    """Призма ідентичності: шість граней беруться з уже вирішеного. Порожню грань не показуємо."""
    dec = platform.agreed(s, project_id)
    say = lambda slot: dec[slot].statement if slot in dec else ""  # noqa: E731
    values = ", ".join(v["name"] for v in sheet(s, project_id, "values") if v.get("name"))
    brief, touch = sheet(s, project_id, "brief"), sheet(s, project_id, "touch")
    found = drafts.people(s, project_id)["portraits"]
    facets = [("Як виглядає", brief.get("mood") or say("concept") or say("idea")), ("Характер", say("character")), ("На чому стоїть", values),
              ("Як поводиться з людьми", "; ".join(t["rule"] for t in touch if t.get("rule"))[:400]),
              ("Кого бачать поруч", say("portraits") or ", ".join(p["name"] for p in found) or say("audience")), ("Ким людина почувається", say("positioning") or say("proposition"))]
    return [{"name": n, "text": t} for n, t in facets if t]


def circle(s: Session, project_id: int) -> list[dict]:
    """Коло бренду: від суті всередині до того, що видно назовні."""
    dec = platform.agreed(s, project_id)
    say = lambda slot: dec[slot].statement if slot in dec else ""  # noqa: E731
    values = ", ".join(v["name"] for v in sheet(s, project_id, "values") if v.get("name"))
    rings = [("Суть", say("final_mission") or say("mission")), ("Характер", say("character")), ("Цінності", values), ("Що змінюється в людини", say("proposition")),
             ("Чому нам вірити", say("positioning")), ("Що видно назовні", "; ".join(t["rule"] for t in sheet(s, project_id, "touch") if t.get("rule"))[:400])]
    return [{"name": n, "text": t} for n, t in rings if t]


def _people_blocks(s: Session, project_id: int) -> list[dict]:
    got, out = drafts.people(s, project_id), []
    for p in got["portraits"]:
        out.append({"key": "portraits", "title": p["name"], "text": p["situation"], "note": f"За портретом {p['people']} з {got['people']} людей.", **PEOPLE,
                    "table": {"head": ["Риса", "Що саме", "Цитата"], "rows": [[t["kind"], t["text"], f"«{t['quotes'][0]['quote']}»" if t["quotes"] else "без цитати, поки припущення"] for t in p["traits"]]}})
    if got["path"]:
        out.append({"key": "path", "title": "Шлях клієнта", **PEOPLE, "table": {"head": ["Етап", "Що робить", "Що відчуває", "Цитата"],
                                                                              "rows": [[x["title"], x["does"], x["feels"], f"«{x['quotes'][0]['quote']}»"] for x in got["path"]]}})
    if got["doubts"]:
        out.append({"key": "doubts", "title": "Через що вагаються", **PEOPLE, "items": [f"{d['text']}: {d['people']}" for d in got["doubts"]], "note": "Число — скільки різних людей про це сказали."})
    return out


def _name_blocks(s: Session, project_id: int) -> list[dict]:
    out = []
    for r in names.rows_of(s, project_id):
        if r.status not in ("main", "spare"):
            continue
        rows = [[CHECKS[k]["title"], RESULTS[c["result"]], c["at"], ", ".join(filter(None, ["класи " + ", ".join(map(str, c["classes"])) if c.get("classes") else "", c.get("note", "")]))] for k in CHECKS if (c := r.checks.get(k))]
        out.append({"key": f"name_{r.status}", "title": f"{r.name} — {names.STATUSES[r.status]}", "text": r.meaning, **WE,
                    "table": {"head": ["Перевірка", "Результат", "Коли", "Що саме"], "rows": rows} if rows else None,
                    "note": "«Збігів не знайдено» не означає «вільна». Останнє слово за патентним повіреним." if rows else "Ще не перевірено."})
    out += _sheet_block(s, project_id, "brief") + _sheet_block(s, project_id, "ownership", "Чиє це: тези для юриста")
    return out


def _platform_blocks(s: Session, project_id: int) -> list[dict]:
    out = _sheet_block(s, project_id, "values") + _sheet_block(s, project_id, "voice") + _sheet_block(s, project_id, "touch")
    for key, title, facets in (("prism", "Призма ідентичності", prism(s, project_id)), ("circle", "Коло бренду", circle(s, project_id))):
        if len(facets) >= 3:
            out.append({"key": key, "title": title, **WE, "table": {"head": ["Грань", "Що вирішили"], "rows": [[f["name"], f["text"]] for f in facets]}, "note": "Складено з ваших рішень, нічого не дописано."})
    return out


def _deeper_blocks(s: Session, project_id: int, step) -> list[dict]:
    """«Копнути глибше»: думки з іменами. Поки хтось не надіслав своїх відповідей на кроці, чужих у книзі немає."""
    if not step.deeper or waiting(s, project_id, step):
        return []
    return [{"key": "deeper", "title": x["question"], "items": [f"{a['name']}: {a['text']}" for a in x["items"]], **THOUGHT} for x in deeper_said(s, project_id, step)]


def _aside_blocks(s: Session, project_id: int) -> list[dict]:
    """Вказівки, які команда прочитала й лишила все як є. Те, що стосується чиєїсь закритої відповіді, сюди не йде."""
    rows, steps = put_aside(s, project_id), project_steps(s, project_id)
    return [{"key": "aside", "title": f"Крок {n}. {steps[n].title}", **WE, "table": {"head": ["Що помітив Сонар", "Чому лишили як є", "Хто"], "rows": [[x["text"], x["reason"], x["by"]] for x in got]}}
            for n in steps if (got := [x for x in rows if x["step"] == n])]


def _ahead(steps: dict, cut: dict, ready: set[str]) -> list[dict]:
    """Сторінки, яких ще немає: з яких кроків вони складуться і про що там буде."""
    out = []
    for k in cut["pages"]:
        made = [x for x in steps.values() if x.page == k]
        if k not in ready and made:
            out.append({"key": k, "title": PAGES[k], "steps": [{"n": x.n, "title": x.title} for x in made],
                        "about": [{"title": t.title, "ask": t.ask} for x in made for t in x.topics if t.slot not in cut["skip"]]})
    return out


def book(s: Session, project_id: int, view: str = "all", files: bool = False) -> dict:
    """files — разом із самими зображеннями, лише для вивантаження."""
    who = {p["user_id"]: p["name"] for p in participants(s, project_id)}
    blocks: dict[str, list[dict]] = {k: [] for k in PAGES}
    rows = {(d.step, d.topic_id): d for d in current_decisions(s, project_id) if d.outcome != "later" and d.statement}
    steps = project_steps(s, project_id)
    for n, step in steps.items():
        for t in step.topics:
            if d := rows.get((n, t.id)):
                full = decision_out(d, who)
                note = GUESS if d.outcome == "check" else {}
                stands = "; ".join(x["text"] for x in d.refs or [] if isinstance(x, dict) and x.get("text"))
                blocks[step.page].append({**full, **note, "note": stands, "key": t.slot, "kind": "decision", "title": t.title, "text": d.statement, "decided": bool(t.decision)})
        blocks[step.page] += _deeper_blocks(s, project_id, step)
    blocks["aside"] = _aside_blocks(s, project_id)
    for page, extra in (("people", _people_blocks), ("platform", _platform_blocks), ("name", _name_blocks)):
        blocks[page] += extra(s, project_id)
    for part in collect(s, "BookPages", {"project_id": project_id, "files": files}):
        for page, extra in part.items():
            blocks[page] += extra
    cut = VIEWS[view]
    pages = [{"key": k, "title": PAGES[k], "blocks": got} for k in cut["pages"] if (got := [b for b in blocks[k] if b["key"] not in cut["skip"]])]
    versions = platform.versions(s, project_id)
    return {"name": _title(s, project_id), "pages": pages, "ahead": _ahead(steps, cut, {p["key"] for p in pages}), "views": [{"key": k, "title": v["title"]} for k, v in VIEWS.items()],
            "platform": {"version": versions[0].version, "at": versions[0].created_at.isoformat()} if versions else None}


def _title(s: Session, project_id: int) -> str:
    main = names.chosen(names.rows_of(s, project_id))
    return main.name if main else get_context(s, project_id).name


def topic_history(s: Session, project_id: int, topic_id: str) -> list[dict]:
    return history(s, project_id, topic_id)


def book_docx(s: Session, project_id: int, view: str = "all", page: str = "") -> bytes:
    data = book(s, project_id, view, files=True)
    pages = [p for p in data["pages"] if not page or p["key"] == page]
    if not pages:
        raise ValueError("Цієї сторінки ще немає: вона з'явиться після рішень на зустрічі")
    out, pictures = [], []
    for p in pages:
        blocks = []
        for b in p["blocks"]:
            notes = [f"Підстава: {b['ground_label']}." if b.get("ground_label") else "", f"Чому: {b['reason']}" if b.get("reason") else "", b.get("note") or "",
                     "Варто переглянути: змінилося " + ", ".join(x["name"] for x in b["stale"]) + "." if b.get("stale") else ""]
            pictures += b.get("images") or []
            items = b.get("items") or [x["caption"] for x in b.get("images") or []]
            blocks.append({"title": b["title"], "text": b.get("text"), "items": items, "table": b.get("table"), "note": " ".join(x for x in notes if x)})
        out.append({"title": p["title"], "blocks": blocks})
    return _with_pictures(build(data["name"], VIEWS[view]["title"] if not page else PAGES[page], out), pictures)


def _with_pictures(data: bytes, pictures: list[dict]) -> bytes:
    """Ставить зображення над їхніми підписами. Якого формату Word не знає, від того лишається підпис."""
    pictures = [x for x in pictures if x.get("data")]
    if not pictures:
        return data
    doc, at = Document(io.BytesIO(data)), 0
    rows = [p for p in doc.paragraphs if p.style.name == "List Bullet"]
    for x in pictures:
        spot = next((i for i in range(at, len(rows)) if rows[i].text == x["caption"]), None)
        if spot is None:
            continue
        at = spot + 1
        run = rows[spot].insert_paragraph_before().add_run()
        try:
            run.add_picture(io.BytesIO(x["data"]), width=PICTURE)
        except (UnrecognizedImageError, ValueError, ZeroDivisionError):
            rows[spot].add_run(" (зображення дивіться в Сонарі)")
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()
