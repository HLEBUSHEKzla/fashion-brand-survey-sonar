"""Що видно в конкурентів на полиці: ціни за категоріями, що розпродано, на що скаржаться."""
import csv
import io
from datetime import date
from statistics import median

from sqlalchemy.orm import Session

from app.modules.competitors.application.commands import TIERS, CompetitorRow, add, listing
from app.shared.events import answer

COLUMNS = {"name": ("name", "назва", "бренд"), "url": ("url", "посилання", "сайт"), "tier": ("tier", "рівень"), "notes": ("notes", "нотатки", "опис"),
           "category": ("category", "категорія", "річ"), "price": ("price", "ціна"), "sold_out": ("sold_out", "розпродано"), "reviews": ("reviews", "відгуки", "відгук", "критика"),
           "date": ("date", "дата"), "strong": ("strong", "сильне"), "weak": ("weak", "слабке"), "take": ("take", "що взяти")}
MAX_ROWS = 500


def clean(facts: dict | None) -> dict:
    """Ціна — додатне число, дата спостереження — справжня дата, решту відкидаємо."""
    f = facts or {}
    prices = [{"category": str(p.get("category", "")).strip()[:80], "price": float(p["price"])} for p in f.get("prices", []) if _positive(p.get("price"))]
    sold = [{"item": str(x.get("item", "")).strip()[:120], "seen_at": _day(x.get("seen_at"))} for x in f.get("sold_out", []) if str(x.get("item", "")).strip()]
    reviews = [str(r).strip()[:1000] for r in f.get("reviews", []) if str(r).strip()]
    words = {k: str(f.get(k) or "").strip()[:500] for k in ("strong", "weak", "take")}
    return {"prices": prices, "sold_out": sold, "reviews": reviews, **words}


def _positive(x) -> bool:
    try:
        return float(x) > 0
    except (TypeError, ValueError):
        return False


def _day(x) -> str:
    try:
        return date.fromisoformat(str(x)).isoformat()
    except ValueError:
        return date.today().isoformat()


def price_map(s: Session, project_id: int) -> list[dict]:
    """Мінімум, середина й максимум за категоріями. Середина — медіана: один люксовий бренд її не зрушить."""
    by: dict[str, list[tuple[float, str]]] = {}
    for c in listing(s, project_id):
        for p in c["facts"]["prices"]:
            by.setdefault(p["category"].lower() or "без категорії", []).append((p["price"], c["name"]))
    return [{"category": k, "min": min(v)[0], "median": median(x for x, _ in v), "max": max(v)[0], "n": len(v), "brands": len({n for _, n in v}),
             "cheapest": min(v)[1], "dearest": max(v)[1]} for k, v in sorted(by.items())]


def seen_once(rows: list[dict]) -> list[str]:
    """Речі, яких не було на полиці лише в один із днів."""
    out = []
    for c in rows:
        days: dict[str, set] = {}
        for x in c["facts"]["sold_out"]:
            days.setdefault(x["item"].lower(), set()).add(x["seen_at"])
        out += [f"{c['name']}: {item}" for item, ds in days.items() if len(ds) == 1]
    return out


def import_table(s: Session, project_id: int, data: bytes) -> dict:
    """Таблиця з конкурентами. Кілька рядків з однією назвою — кілька цін одного бренду."""
    text = data.decode("utf-8-sig")
    sample = text[:2000]
    rows = list(csv.DictReader(io.StringIO(text), delimiter=";" if sample.count(";") > sample.count(",") else ","))[:MAX_ROWS]
    head = {k: next((c for c in (rows[0] if rows else {}) if c and c.strip().lower() in names), None) for k, names in COLUMNS.items()}
    if not head["name"]:
        raise ValueError("У таблиці має бути стовпець «назва»")
    known = {c.name.lower(): c for c in s.query(CompetitorRow).filter(CompetitorRow.project_id == project_id)}
    added = 0
    for r in rows:
        get = lambda k, row=r: (row.get(head[k]) or "").strip() if head[k] else ""  # noqa: E731
        name = get("name")
        if not name:
            continue
        c = known.get(name.lower())
        if c is None:
            tier = next((k for k, v in TIERS.items() if get("tier").lower() in (k, v)), "niche")
            c = known[name.lower()] = add(s, project_id, name[:200], tier, get("url")[:300], get("notes"))
            added += 1
        f = clean(c.facts)
        price = get("price").replace(" ", "").replace("\u00a0", "").replace(",", ".")
        if _positive(price):
            f["prices"].append({"category": get("category"), "price": float(price)})
        f["sold_out"] += [{"item": x.strip(), "seen_at": get("date")} for x in get("sold_out").split(";") if x.strip()]
        f["reviews"] += [get("reviews")] if get("reviews") else []
        f |= {k: get(k) for k in ("strong", "weak", "take") if get(k)}
        c.facts = clean(f)
    s.commit()
    return {"rows": len(rows), "added": added}


def _facts(s: Session, payload: dict) -> dict:
    rows = listing(s, payload["project_id"])
    once = seen_once(rows)
    return {"competitors": len(rows), "sold_out_once": len(once), "sold_out_once_names": ", ".join(once[:3]) or None,
            "competitor_reviews": sum(len(c["facts"]["reviews"]) for c in rows)}


def _texts(s: Session, payload: dict) -> dict:
    if payload["step"] not in (2, 3):
        return {}
    return {"texts": [{"title": f"Конкурент «{c['name']}»", "text": "\n".join([c["notes"], *c["facts"]["reviews"]])[:1500]} for c in listing(s, payload["project_id"])[:8]]}


answer("JourneyFacts", _facts)
answer("JourneyTexts", _texts)
