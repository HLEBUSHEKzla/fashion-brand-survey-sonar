"""Звірка висновків із дослідженнями інших людей (ТЗ шляху, 8.4).

Порядок важливий. Спершу зафіксовано власні висновки, лише потім дивимось назовні. Знайдене ніколи не піднімає
рівень доказовості: ті люди не ваші. Доречна суперечність знижує довіру на один крок і просить дешевої перевірки.
"""
import logging
from datetime import datetime

from pydantic import BaseModel, Field
from sqlalchemy import JSON, DateTime, Integer, String, Text, delete, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.modules.identity.api import members
from app.modules.ingestion.api import fragments, groups
from app.modules.llm.api import LLMOutputError, documents_block, get_gateway, rough_price
from app.modules.methods.api import is_verbatim, param
from app.modules.prioritization.api import assumption_queue, signal_rows
from app.modules.projects.api import get_context
from app.modules.research.domain.query import leaks, same_title
from app.modules.research.infrastructure.catalogs import Catalog, CatalogDown, OfflineCatalog, OpenCatalog
from app.shared.config import get_settings
from app.shared.db import Base, SessionLocal, utcnow
from app.shared.events import answer, collect, publish, subscribe
from app.shared.prompts import load_prompt

log = logging.getLogger("sonar.research")
STATUS = {"found": "знайдено", "none": "досліджень не знайшли. Це не спростовує висновку", "not_checked": "дослідження не перевірено"}
CHEAPEST = {"future": "запропонуйте річ десятьом незнайомим і порахуйте, скільки справді заплатять",
            "cause": "покажіть дві однакові речі, що різняться лише цією деталлю, і подивіться, що оберуть",
            "experience": "попросіть п'ятьох людей показати останню покупку або річ із шафи"}


class LiteratureRow(Base):
    """Одне джерело біля одного висновку. Рядок без джерела означає, що шукали й не знайшли або не змогли шукати."""

    __tablename__ = "external_evidence"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(Integer, index=True)
    target: Mapped[str] = mapped_column(Text)                       # гіпотеза або висновок
    claims: Mapped[list] = mapped_column(JSON, default=list)        # висновки людей, яких це стосується
    status: Mapped[str] = mapped_column(String(12), default="found")
    kind: Mapped[str] = mapped_column(String(8), default="paper")   # paper | web
    stance: Mapped[str] = mapped_column(String(12), default="")     # supports | contradicts
    source: Mapped[dict] = mapped_column(JSON, default=dict)        # title, doi або url, year, venue, finding, quote, country, sample, goods, measured…
    counts: Mapped[bool] = mapped_column(default=False)             # чи може знизити довіру
    checked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class QueryPair(BaseModel):
    id: str
    topic: str
    support: str = Field(description="запит, що шукає підтвердження")
    refute: str = Field(description="запит, що шукає спростування")


class QueriesOut(BaseModel):
    items: list[QueryPair]


class Compared(BaseModel):
    id: str
    stance: str = Field(description="supports | contradicts | neither")
    finding: str
    quote: str
    country: str = ""
    sample: str = ""
    goods: str = ""
    measured: str = Field(description="words | deeds | unknown")
    similar: str = Field(description="high | medium | low")
    why_similar: str = ""
    primary: str = ""


class CompareOut(BaseModel):
    items: list[Compared]


def catalog() -> Catalog:
    return OfflineCatalog() if get_settings().llm_mode == "fake" else OpenCatalog()


def targets(s: Session, project_id: int) -> list[dict]:
    """Що звіряти: верх черги припущень, а якщо гіпотез немає, то найслабше підперті висновки людей."""
    limit = param("literature_check", "max_hypotheses")
    queue = [{"text": h["text"], "claims": [x["claim"] for x in h["heard"]], "why": "важливе й погано підперте"} for h in assumption_queue(s, project_id)]
    known = {c for q in queue for c in q["claims"]}
    weak = sorted((x for x in signal_rows(s, project_id) if x.claim not in known), key=lambda x: (x.level, -x.n_respondents))
    queue += [{"text": x.claim, "claims": [x.claim], "why": f"висновок людей, рівень «{x.level_label}»"} for x in weak if x.n_respondents >= 2]
    return queue[:limit]


def _names(s: Session, project_id: int) -> list[str]:
    ctx = get_context(s, project_id)
    people = [w for m in members(s, project_id) for w in (m["name"], *m["name"].split())]
    return [ctx.name, *people]


def private_texts(s: Session, project_id: int) -> list[str]:
    """Слова людей і самих засновників: жодне не має піти в пошук дослівно."""
    return [f["text"] for f in fragments(s, project_id, limit=100000)] + [t for part in collect(s, "PrivateTexts", {"project_id": project_id}) for t in part["texts"]]


def _queries(s: Session, project_id: int, chosen: list[dict]) -> dict[int, QueryPair]:
    """Запити складає модель, а код перевіряє, що в них немає нічого особистого. Підозрілий запит не відправляється."""
    system, _ = load_prompt("research", "queries")
    docs = documents_block([{"id": f"C{i}", "text": t["text"]} for i, t in enumerate(chosen)])
    res = get_gateway().run(task="research.queries", system=system, user=f"{docs}\nСклади два запити для кожного висновку.", schema=QueriesOut,
                            effort="low", max_tokens=3000, project_id=project_id)
    names, private = _names(s, project_id), private_texts(s, project_id)
    out = {}
    for q in res.parsed.items:
        i = int(q.id[1:]) if q.id[1:].isdigit() else -1
        if 0 <= i < len(chosen):
            for side in ("support", "refute"):
                if why := leaks(getattr(q, side), names, private):
                    log.warning("Запит відхилено: %s", ", ".join(why))
                    setattr(q, side, "")
            if q.support and q.refute:  # шукати лише «за» або лише «проти» не можна: знайдеться саме те, що шукали
                out[i] = q
    return out


def _find(cat: Catalog, q: QueryPair) -> list[dict]:
    """Спершу останні роки. Старше беремо, лише якщо це огляд або нового замало."""
    since = utcnow().year - param("literature_check", "recent_years")
    found: dict[str, dict] = {}
    for query in (q.refute, q.support):
        if not query:
            continue
        fresh = cat.search(query, since, 4)
        older = [w for w in cat.search(query, None, 6) if w["review"] or len(fresh) < 2]
        for w in [*fresh, *older]:
            found.setdefault(w["doi"].lower(), w)
    checked = []
    for w in list(found.values())[:10]:
        if w["retracted"]:
            continue
        real = cat.confirm(w["doi"])
        if real and not real["retracted"] and same_title(w["title"], real["title"]):
            checked.append(w)
    return checked


def _compare(project_id: int, claim: str, goods: str, works: list[dict]) -> list[Compared]:
    system, _ = load_prompt("research", "compare")
    docs = documents_block([{"id": f"W{i}", "year": w["year"], "text": f"{w['title']}\n{w['abstract']}"} for i, w in enumerate(works)])
    user = f"<claim>\n{claim}\n</claim>\n<goods>{goods}</goods>\n{docs}\nПорівняй кожну працю з висновком за схемою."
    return get_gateway().run(task="research.compare", system=system, user=user, schema=CompareOut, effort="low", max_tokens=5000,
                             project_id=project_id).parsed.items


def estimate(s: Session, project_id: int, n: int) -> float:
    """Орієнтовна ціна до натискання: один виклик на запити і по одному порівнянню на висновок."""
    return round(rough_price(1500 + 200 * n, 500) + n * rough_price(12000, 1500), 2) if n else 0.0


def check(s: Session, project_id: int, texts: list[str] | None = None, cat: Catalog | None = None) -> dict:
    if not signal_rows(s, project_id):
        raise ValueError("Спершу розберіть і збережіть відповіді своїх людей. Інакше чуже дослідження підкаже, що в них шукати.")
    options = targets(s, project_id)
    known = {t["text"]: t for t in options}
    limit = param("literature_check", "max_hypotheses")
    chosen = [known.get(t) or {"text": t, "claims": [t]} for t in (texts or list(known))][:limit]
    if not chosen:
        raise ValueError("Немає висновків, які варто звіряти")
    cat = cat or catalog()
    goods = get_context(s, project_id).goods
    try:
        queries = _queries(s, project_id, chosen)
    except LLMOutputError:
        queries = {}
    for i, t in enumerate(chosen):
        rows = _one(cat, project_id, t, goods, queries.get(i))
        s.execute(delete(LiteratureRow).where(LiteratureRow.project_id == project_id, LiteratureRow.target == t["text"]))
        s.add_all(rows)
        s.commit()
    publish(s, "ExternalEvidenceChecked", {"project_id": project_id})
    return literature(s, project_id)


def _one(cat: Catalog, project_id: int, t: dict, goods: str, q: QueryPair | None) -> list[LiteratureRow]:
    blank = lambda status: [LiteratureRow(project_id=project_id, target=t["text"], claims=t["claims"], status=status, source={})]  # noqa: E731
    if q is None or not (q.support or q.refute):
        return blank("not_checked")
    try:
        works = _find(cat, q)
    except CatalogDown as exc:
        log.warning("Каталог недоступний: %s", exc)
        return blank("not_checked")
    if not works:
        return blank("none")
    try:
        compared = _compare(project_id, t["text"], goods, works)
    except LLMOutputError:
        return blank("not_checked")
    rows, primaries = [], set()
    for c in compared:
        i = int(c.id[1:]) if c.id[1:].isdigit() else -1
        if not 0 <= i < len(works) or c.stance not in ("supports", "contradicts") or not is_verbatim(c.quote, works[i]["abstract"], case_sensitive=False):
            continue
        w = works[i]
        root = (c.primary or w["title"]).strip().lower()
        if root in primaries or any(same_title(root, p) for p in primaries):  # переказ того самого першоджерела
            continue
        primaries.add(root)
        measured = c.measured if c.measured in ("words", "deeds") else "unknown"
        rows.append(LiteratureRow(project_id=project_id, target=t["text"], claims=t["claims"], stance=c.stance,
                                  counts=c.similar in ("high", "medium") and measured != "unknown",
                                  source={"title": w["title"], "doi": w["doi"], "url": f"https://doi.org/{w['doi']}", "year": w["year"], "venue": w["venue"],
                                          "finding": c.finding, "quote": c.quote, "country": c.country, "sample": c.sample, "goods": c.goods, "measured": measured,
                                          "similar": c.similar, "why_similar": c.why_similar, "read": "анотація", "funders": [f for f in w["funders"] if f]}))
    return rows or blank("none")


# ---------- показ ----------

def _reasons(rows: list[LiteratureRow], all_own: bool) -> list[str]:
    """Чому в інших могло вийти інакше. Перелічуємо лише те, що видно з картки джерела; хто правий, Сонар не вирішує."""
    out, year = [], utcnow().year
    src = [r.source for r in rows]
    if any(x.get("country") for x in src):
        out.append("інша країна: " + ", ".join(sorted({x["country"] for x in src if x.get("country")})))
    if any(x.get("similar") != "high" for x in src):
        out.append("інша категорія речей")
    if any((x.get("year") or year) < year - 5 for x in src):
        out.append("дослідження давнє")
    if any(x.get("measured") == "deeds" for x in src):
        out.append("вони дивилися на покупки, а ми питали словами")
    if all_own:
        out.append("нам відповідали переважно ті, хто вас уже знає")
    return out


def literature(s: Session, project_id: int) -> dict:
    rows = list(s.scalars(select(LiteratureRow).where(LiteratureRow.project_id == project_id).order_by(LiteratureRow.id)))
    kinds = {x.claim: x.claim_kind for x in signal_rows(s, project_id, include_rejected=True)}
    g = groups(s, project_id)
    by: dict[str, list[LiteratureRow]] = {}
    for r in rows:
        by.setdefault(r.target, []).append(r)
    checked = []
    for target, xs in by.items():
        real = [r for r in xs if r.status == "found"]
        against = [r for r in real if r.stance == "contradicts"]
        kind = next((kinds[c] for c in xs[0].claims if kinds.get(c)), "future")
        checked.append({
            "target": target, "claims": xs[0].claims, "status": xs[0].status, "status_label": STATUS[xs[0].status], "checked_at": xs[0].checked_at.isoformat(),
            "supports": sum(r.stance == "supports" for r in real), "contradicts": len(against), "sources": [{**r.source, "stance": r.stance, "counts": r.counts} for r in real],
            "reasons": _reasons(against, g["own"] > g["strangers"]) if against else [], "cheapest": CHEAPEST.get(kind, CHEAPEST["future"]) if against else ""})
    options = targets(s, project_id) if kinds else []
    return {"ready": bool(kinds), "targets": options, "price": estimate(s, project_id, len(options)), "checked": checked,
            "note": "Чужі дослідження не замінюють ваших людей. Надійності висновків вони не додають."}


def _strong_against(s: Session, project_id: int) -> list[LiteratureRow]:
    q = select(LiteratureRow).where(LiteratureRow.project_id == project_id, LiteratureRow.stance == "contradicts", LiteratureRow.counts.is_(True))
    return list(s.scalars(q))


def _facts(s: Session, payload: dict) -> dict:
    pid = payload["project_id"]
    support = {r.target for r in s.scalars(select(LiteratureRow).where(LiteratureRow.project_id == pid, LiteratureRow.stance == "supports")) if not r.claims}
    return {"literature_contradicts": len({r.target for r in _strong_against(s, pid)}), "literature_only": len(support)}


def _contradictions(s: Session, payload: dict) -> dict:
    out = {}
    for r in _strong_against(s, payload["project_id"]):
        for c in r.claims:
            out.setdefault(c, f"Дослідження показує інше: {r.source['finding']} ({r.source['year']}).")
    return out


def _on_reworded(p: dict) -> None:
    with SessionLocal() as s:
        for r in s.scalars(select(LiteratureRow).where(LiteratureRow.project_id == p["project_id"])):
            if p["old"] in r.claims:
                r.claims = [p["new"] if c == p["old"] else c for c in r.claims]
        s.commit()


subscribe("ClaimReworded", _on_reworded)
answer("JourneyFacts", _facts)
answer("ExternalContradictions", _contradictions)
