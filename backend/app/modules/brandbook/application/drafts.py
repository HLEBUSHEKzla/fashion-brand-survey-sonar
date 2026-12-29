"""Портрети, шлях клієнта і варіанти «чому саме ми». Модель пропонує, код лишає тільки те, що має цитату або висновок."""
import json
from datetime import datetime, timezone

from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.modules.brandbook.infrastructure.models import DraftRow
from app.modules.competitors.api import listing as competitors
from app.modules.journey.api import by_slot, mark_changed, sheet
from app.modules.llm.api import get_gateway, rough_price
from app.modules.methods.api import doubts_coverage, is_verbatim
from app.modules.prioritization.api import quotes_of, signal_rows
from app.modules.projects.api import get_context
from app.modules.search.api import corpus_context
from app.shared.db import utcnow
from app.shared.prompts import load_prompt

STAGES = {"need": "треба купити", "search": "шукає", "compare": "порівнює", "buy": "платить", "get": "отримує", "wear": "носить", "again": "купить ще"}
KINDS = ("хто", "потреба", "біль", "що радує", "що переконує", "що спиняє", "ціна", "її слова")


class Said(BaseModel):
    fragment_id: str
    quote: str = Field(description="дослівно")


class TraitOut(BaseModel):
    kind: str
    text: str
    quotes: list[Said]


class PortraitOut(BaseModel):
    name: str
    situation: str
    traits: list[TraitOut]


class StageOut(BaseModel):
    stage: str
    does: str
    feels: str = ""
    quotes: list[Said]


class DoubtOut(BaseModel):
    text: str
    quotes: list[Said]


class PeopleOut(BaseModel):
    portraits: list[PortraitOut]
    path: list[StageOut]
    doubts: list[DoubtOut]


class VariantOut(BaseModel):
    text: str
    for_keys: list[str]
    against_keys: list[str]
    gives_up: str
    rival: str = ""


class VariantsOut(BaseModel):
    variants: list[VariantOut]


def latest(s: Session, project_id: int, kind: str) -> DraftRow | None:
    return s.scalar(select(DraftRow).where(DraftRow.project_id == project_id, DraftRow.kind == kind).order_by(DraftRow.id.desc()))


def _store(s: Session, project_id: int, kind: str, data: dict) -> DraftRow:
    s.execute(delete(DraftRow).where(DraftRow.project_id == project_id, DraftRow.kind == kind))
    row = DraftRow(project_id=project_id, kind=kind, data=data)
    s.add(row)
    s.commit()
    return row


def build_people(s: Session, project_id: int) -> dict:
    corpus, by_code = corpus_context(s, project_id)
    if not by_code:
        raise ValueError("Ще немає відповідей людей. Додайте анкети чи інтерв'ю")
    system, _ = load_prompt("brandbook", "people", goods=get_context(s, project_id).goods)
    res = get_gateway().run(task="brandbook.people", system=system, schema=PeopleOut, effort="medium", max_tokens=16000, cached_context=corpus, project_id=project_id,
                            user="Збери портрети, шлях клієнта і сумніви за схемою.")

    def real(quotes: list[Said]) -> list[dict]:
        out, seen = [], set()
        for q in quotes:
            f = by_code.get(q.fragment_id)
            if f and (f["code"], q.quote) not in seen and is_verbatim(q.quote, f["text"], case_sensitive=False):
                seen.add((f["code"], q.quote))
                out.append({"fragment": f["code"], "who": f["respondent"], "quote": q.quote.strip()})
        return out

    portraits = []
    for p in res.parsed.portraits[:3]:
        # риса, під якою не лишилося справжньої цитати, стоїть «без цитат», а чи лишити її здогадом, питає вказівка В2.3
        traits = [{"kind": t.kind if t.kind in KINDS else "хто", "text": t.text.strip(), "quotes": real(t.quotes), "guess": False} for t in p.traits if t.text.strip()]
        if any(t["quotes"] for t in traits):  # портрет без жодної справжньої цитати — вигадка
            portraits.append({"id": len(portraits) + 1, "name": p.name.strip(), "situation": p.situation.strip(), "traits": traits})
    path = [{"stage": x.stage, "title": STAGES[x.stage], "does": x.does.strip(), "feels": x.feels.strip(), "quotes": got}
            for x in res.parsed.path if x.stage in STAGES and (got := real(x.quotes))]
    path.sort(key=lambda x: list(STAGES).index(x["stage"]))
    doubts = [{"text": d.text.strip(), "quotes": got} for d in res.parsed.doubts if (got := real(d.quotes))]
    had = latest(s, project_id, "people") is not None
    _store(s, project_id, "people", {"portraits": portraits, "path": path, "doubts": doubts})
    if had:
        mark_changed(s, project_id, "audience", "портрети зібрано заново")
    return people(s, project_id)


def _voices(quotes: list[dict]) -> set[str]:
    return {q["who"] for q in quotes}


def people(s: Session, project_id: int) -> dict:
    row = latest(s, project_id, "people")
    corpus, by_code = corpus_context(s, project_id)
    price = rough_price(len(corpus), 5000)
    if row is None:
        return {"ready": False, "portraits": [], "path": [], "doubts": [], "kinds": KINDS, "price": price, "people": len({f["respondent"] for f in by_code.values()})}
    data = row.data
    return {"ready": True, "kinds": KINDS, "price": price, "people": len({f["respondent"] for f in by_code.values()}), "at": row.created_at.isoformat(),
            "portraits": [{**p, "people": len(_voices([q for t in p["traits"] for q in t["quotes"]])),
                           "traits": [{**t, "people": len(_voices(t["quotes"]))} for t in p["traits"]]} for p in data["portraits"]],
            "path": data["path"], "doubts": sorted(({**d, "people": len(_voices(d["quotes"]))} for d in data["doubts"]), key=lambda d: -d["people"])}


def edit_portrait(s: Session, project_id: int, portrait_id: int, patch: dict) -> dict:
    """Засновники уточнюють портрет. Дописане ними лишається без цитат, і це видно."""
    row = latest(s, project_id, "people")
    if row is None or portrait_id not in {p["id"] for p in row.data["portraits"]}:
        raise KeyError(portrait_id)
    data = json.loads(json.dumps(row.data))
    p = next(x for x in data["portraits"] if x["id"] == portrait_id)
    for k in ("name", "situation"):
        if (patch.get(k) or "").strip():
            p[k] = patch[k].strip()
    if (i := patch.get("drop")) is not None:
        p["traits"].pop(_at(p["traits"], i))
    if (i := patch.get("guess")) is not None:
        p["traits"][_at(p["traits"], i)]["guess"] = True
    if new := patch.get("add"):
        if not (new.get("text") or "").strip():
            raise ValueError("Напишіть, що додати до портрета")
        p["traits"].append({"kind": new.get("kind") if new.get("kind") in KINDS else "хто", "text": new["text"].strip(), "quotes": [], "guess": False, "by": "team"})
    row.data = data
    s.commit()
    return people(s, project_id)


def _at(xs: list, i: int) -> int:
    if not 0 <= i < len(xs):
        raise KeyError(i)
    return i


def doubts(s: Session, project_id: int) -> dict:
    """Сумніви людей і чи є на них відповідь у картці товару."""
    found = people(s, project_id)["doubts"]
    said = [a for a in sheet(s, project_id, "answers") if a.get("doubt") and a.get("answer")]
    replies = {d["text"]: next((a["answer"] for a in said if _same(a["doubt"], d["text"])), "") for d in found}
    cover = doubts_coverage({d["text"]: d["people"] for d in found}, [k for k, v in replies.items() if v])
    return {"doubts": [{**d, "answer": replies[d["text"]]} for d in found], "share": cover["share"], "left": len(cover["left"]), "top": cover["top"],
            "people": len({q["who"] for d in found for q in d["quotes"]})}


def _same(a: str, b: str) -> bool:
    stems = lambda t: {w[:5] for w in t.lower().split() if len(w) > 3}  # noqa: E731
    x, y = stems(a), stems(b)
    return a.strip().lower() == b.strip().lower() or bool(x and y and len(x & y) / min(len(x), len(y)) >= 0.6)


def build_propositions(s: Session, project_id: int) -> dict:
    rows = [r for r in signal_rows(s, project_id) if r.level >= 2] or signal_rows(s, project_id)
    if not rows:
        raise ValueError("Ще немає висновків дослідження. Спершу розберіть відповіді людей")
    keys = {r.key for r in rows}
    slots = {k: d.statement for k in ("idea", "audience", "limits", "competitors", "real_audience") if (d := by_slot(s, project_id, k))}
    user = (f"<founders>\n{json.dumps(slots, ensure_ascii=False, indent=1)}\n</founders>\n<conclusions>\n"
            + json.dumps([{"key": r.key, "claim": r.claim, "level": r.level_label, "people": r.n_respondents, "against": len({c["respondent"] for c in r.counter_evidence}),
                           "quotes": [e["quote"] for e in r.evidence[:3]]} for r in rows[:20]], ensure_ascii=False, indent=1)
            + "\n</conclusions>\n<competitors>\n" + json.dumps([{"name": c["name"], "notes": c["notes"], "positioning": c["profile"].get("positioning", "")}
                                                              for c in competitors(s, project_id)[:10]], ensure_ascii=False) + "\n</competitors>\nЗапропонуй варіанти за схемою.")
    system, _ = load_prompt("brandbook", "propositions", goods=get_context(s, project_id).goods)
    res = get_gateway().run(task="brandbook.propositions", system=system, user=user, schema=VariantsOut, effort="medium", max_tokens=5000, project_id=project_id)
    good = []
    for v in res.parsed.variants[:3]:
        plus = [k for k in dict.fromkeys(v.for_keys) if k in keys]
        if v.text.strip() and plus:
            good.append({**v.model_dump(), "for_keys": plus, "against_keys": [k for k in dict.fromkeys(v.against_keys) if k in keys and k not in plus]})
    _store(s, project_id, "propositions", {"variants": good})
    return propositions(s, project_id)


def propositions(s: Session, project_id: int) -> dict:
    row, rows = latest(s, project_id, "propositions"), signal_rows(s, project_id)
    title = {r.key: r for r in rows}
    say = lambda ks: [{"key": k, "claim": title[k].claim, "level_label": title[k].level_label, "people": title[k].n_respondents} for k in ks if k in title]  # noqa: E731
    return {"ready": row is not None, "price": rough_price(9000, 1500), "possible": bool(rows), "variants": [
        {"text": v["text"], "gives_up": v["gives_up"], "rival": v["rival"], "for": say(v["for_keys"]), "against": say(v["against_keys"]),
         # «проти» — це і висновки, що заперечують варіант, і люди, які сперечаються з його опорою
         "quotes_for": quotes_of(rows, v["for_keys"], 2)["for"][:4], "quotes_against": (quotes_of(rows, v["against_keys"], 2)["for"] + quotes_of(rows, v["for_keys"], 2)["against"])[:4]}
        for v in (row.data["variants"] if row else [])]}


def months_old(row: DraftRow | None) -> int | None:
    if row is None:
        return None
    at: datetime = row.created_at if row.created_at.tzinfo else row.created_at.replace(tzinfo=timezone.utc)
    return int((utcnow() - at).days / 30.4)
