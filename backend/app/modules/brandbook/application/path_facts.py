"""Що книга повідомляє шляху: числа для вказівок і тексти, які звіряє модель."""
from sqlalchemy.orm import Session

from app.modules.brandbook.application import drafts, names, platform
from app.modules.brandbook.domain.naming import done
from app.modules.brandbook.domain.promises import unproven
from app.modules.competitors.api import listing as competitors, price_map
from app.modules.journey.api import sheet, short_list, values_of
from app.modules.methods.api import association_match
from app.modules.prioritization.api import answer_checks
from app.shared.events import answer
from statistics import median


def _far(s: Session, project_id: int, viewer_id: int | None = None) -> tuple[float | None, str | None]:
    """Наскільки «схожий на нас» бренд дорожчий чи дешевший. Беремо лише тих, кого назвали схожими, або всіх, якщо не назвали.

    У бренду буває кілька категорій, а ціну люди називали за одну річ. Тому порівнюємо з найближчою ціною: рюкзак не робить дорогим того, хто шиє й сумки.
    """
    rows = [c for c in competitors(s, project_id) if c["facts"]["prices"]]
    said = [str(x).lower() for a in values_of(s, project_id, "q2.3", viewer_id=viewer_id) for x in [*a["text"].splitlines(), *(a["value"] if isinstance(a["value"], list) else [])]]
    alike = [c for c in rows if any(c["name"].lower() in x for x in said if not x.strip().startswith("не ми"))] or rows
    checks = answer_checks(s, project_id)["price"]
    ours = checks["corrected"] if checks else median([p["median"] for p in price_map(s, project_id)] or [0])
    if not ours or not alike:
        return None, None
    ratio = {c["name"]: min(max(p["price"] / ours, ours / p["price"]) for p in c["facts"]["prices"]) for c in alike}
    top = max(ratio, key=ratio.get)
    return round(ratio[top], 1), top


def facts(s: Session, payload: dict) -> dict:
    pid = payload["project_id"]
    people, about = drafts.people(s, pid), drafts.doubts(s, pid)
    rows = [r for r in names.rows_of(s, pid) if r.status != "out"]
    main = names.chosen(rows)
    asked = main or max((r for r in rows if r.heard), key=lambda r: len(r.heard), default=None)
    match = association_match(names.intended(s, pid), [h["words"] for h in asked.heard]) if asked else None
    heard = [w for h in (asked.heard if asked else []) for w in dict.fromkeys(h["words"])]
    exact = (main.checks.get("exact") or {}) if main else {}
    missing = sorted(names.needed_classes(s, pid) - set(exact.get("classes", []))) if exact else []
    ratio, far = _far(s, pid, payload.get("viewer_id"))
    said = [d.statement for k, d in platform.agreed(s, pid).items() if k in dict(platform.SLOTS)] + [sheet(s, pid, "voice").get("samples", "")]
    left = next((d for d in about["doubts"] if not d["answer"]), None)
    return {
        "portraits": len(people["portraits"]), "portrait_months": drafts.months_old(drafts.latest(s, pid, "people")),
        "traits_without_quotes": sum(not t["quotes"] and not t["guess"] for p in people["portraits"] for t in p["traits"]),
        "unproven_words": short_list(unproven(said)),
        "names_count": len(rows), "names_checked": sum(done(r.checks, "exact") and done(r.checks, "similar") for r in rows),
        "name_chosen": main.name if main else None, "name_checks": len(main.checks) if main else 0,
        "name_exact_checked": bool(main and done(main.checks, "exact")), "name_similar_checked": bool(main and done(main.checks, "similar")),
        "classes_missing": ", ".join(map(str, missing)) or None,
        "association_people": match["n"] if match else 0, "association_share": match["share"] if match else None,
        "association_top": max(dict.fromkeys(heard), key=heard.count) if heard else None,
        "far_ratio": ratio, "far_competitor": far,
        "doubts_left": about["left"], "doubt_top": left["text"] if left else None, "doubt_top_people": left["people"] if left else None, "doubt_people": about["people"],
    }


def texts(s: Session, payload: dict) -> dict:
    pid, n, out = payload["project_id"], payload["step"], []
    if n in (2, 3):
        out += [{"title": f"Портрет «{p['name']}»", "text": p["situation"] + "\n" + "\n".join(f"{t['kind']}: {t['text']}" for t in p["traits"])} for p in drafts.people(s, pid)["portraits"]]
    if n == 4:
        out += [{"title": f"Назва «{r.name}»", "text": f"{r.name}. {r.meaning}".strip()} for r in names.rows_of(s, pid) if r.status in ("main", "spare", "final")]
    if n >= 4 and (rows := platform.versions(s, pid)):
        out.append({"title": "Платформа бренду", "text": rows[0].text[:6000]})
    return {"texts": out}


def chat_sources(s: Session, payload: dict) -> dict:
    """Чат відповідає і з книги: рішення команди позначено інакше, ніж слова людей."""
    out = [{"id": "book:platform", "title": "Платформа бренду", "text": rows[0].text}] if (rows := platform.versions(s, payload["project_id"])) else []
    from app.modules.brandbook.application.book import PAGES, book  # книга збирає всі модулі, тому імпорт тут
    for p in book(s, payload["project_id"])["pages"]:
        if p["key"] == "platform":
            continue
        body = "\n".join(f"{b['title']} ({b.get('ground_label', '')}): {b['text']}" for b in p["blocks"] if b.get("kind") == "decision")
        if body:
            out.append({"id": f"book:{p['key']}", "title": f"Книга бренду, «{PAGES[p['key']]}»", "text": body})
    return {"sources": out}


answer("JourneyFacts", facts)
answer("JourneyTexts", texts)
answer("ChatSources", chat_sources)
