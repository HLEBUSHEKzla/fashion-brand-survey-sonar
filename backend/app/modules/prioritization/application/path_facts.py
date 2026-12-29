"""Що висновки дослідження повідомляють шляху створення бренду: числа для вказівок, тексти й картину «за» і «проти»."""
import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.methods.api import FUTURE, CAUSE, assumption_priority, criteria
from app.modules.prioritization.application.closed import _forms
from app.modules.prioritization.application.links import links
from app.modules.prioritization.application.ours import our_facts
from app.modules.prioritization.application.sides import side_facts
from app.modules.prioritization.application.words import answer_checks
from app.modules.prioritization.infrastructure.models import HypothesisCheckRow, SignalRow
from app.modules.survey_plan.api import get_plan
from app.shared.events import answer

SIZE = re.compile(r"розмір", re.I)


def _rows(s: Session, project_id: int) -> list[SignalRow]:
    rows = s.scalars(select(SignalRow).where(SignalRow.project_id == project_id))
    return sorted((x for x in rows if (x.review or {}).get("status") != "rejected"), key=lambda x: (-x.level, -x.n_respondents))


def named_sizes(s: Session, project_id: int) -> dict[str, int]:
    """Скільки людей назвали кожен розмір."""
    rows, _, questions = _forms(s, project_id)
    qid = next((k for k, q in questions.items() if q.get("method") == "size" or (q.get("type") == "single" and SIZE.search(q.get("text", "")))), None)
    if not qid:
        return {}
    count = {o: sum(criteria.picks(r.get(qid, ""), [o]) for r in rows) for o in questions[qid].get("options") or []}
    return {o: k for o, k in count.items() if k}


def facts(s: Session, payload: dict) -> dict:
    pid = payload["project_id"]
    rows, words, found = _rows(s, pid), answer_checks(s, pid), links(s, pid)
    extra = lambda x: x.extra or {}  # noqa: E731
    base = lambda x: extra(x).get("words_level") or x.level  # noqa: E731
    only_words = lambda x: (extra(x).get("ceiling") or {}).get("only_words", True)  # noqa: E731
    intent, price = words["intent"] or {}, words["price"] or {}
    everyone, sure = intent.get("all", {}).get("share"), (intent.get("sure") or {}).get("share")
    sizes = named_sizes(s, pid)
    top = next((x for x in found["links"] if x["direction"] == "частіше"), found["links"][0] if found["links"] else None)
    return {
        "signals_count": len(rows),
        "own_only_signals": sum(bool(extra(x).get("own_only")) and base(x) >= 2 for x in rows),
        "single_voice": sum(x.n_respondents == 1 for x in rows),
        "future_only_words": sum(x.claim_kind == FUTURE and base(x) >= 2 and only_words(x) for x in rows),
        "cause_signals": sum(x.claim_kind == CAUSE and only_words(x) for x in rows),
        "suspicious_changed": sum(bool((extra(x).get("sensitivity") or {}).get("changed")) for x in rows),
        "versions_differ": sum(v["differs"] for v in words["versions"]),
        "fans_not_buyers": intent.get("fans_not_buyers", 0), "intent_all": everyone, "intent_sure": sure,
        "certainty_shift": everyone - sure if everyone is not None and sure is not None else None,
        "margin_one_in": (intent.get("margin") or {}).get("one_in"),
        "survey_price": round(price["named"]) if price else None, "survey_price_corrected": round(price["corrected"]) if price else None,
        "survey_price_max": round(price["high"]) if price.get("high") else None,
        "sizes_named": sum(sizes.values()), "sizes_hint": ", ".join(f"{o} — {k}" for o, k in sorted(sizes.items(), key=lambda kv: -kv[1])[:4]) or None,
        "links_found": len(found["links"]) + found["more"], "links_tested": found["tested"],
        "link_a": _asked(top["a"]) if top else None, "link_b": _asked(top["b"]) if top else None,
        **our_facts(s, pid), **side_facts(s, pid),
    }


def _asked(side: dict) -> str:
    """Про що питали. Самі варіанти відповіді на кшталт «ні» без запитання нічого не пояснюють."""
    return side["option"] if side["said"] else side["text"].rstrip("?. ")


def texts(s: Session, payload: dict) -> dict:
    """Висновки для моделі: саме їх вона порівнює з рішеннями засновників."""
    if payload["step"] < 2:
        return {}
    out = []
    for x in _rows(s, payload["project_id"])[:12]:
        quotes = "; ".join(f"«{e['quote']}»" for e in x.evidence[:2])
        out.append({"title": f"Висновок «{x.title}» ({x.level_label})", "text": f"{x.claim}\n{quotes}"})
    return {"texts": out}


def evidence(s: Session, payload: dict) -> dict:
    """Точка рішення про нішу: що за неї, що проти і на скільки помилок вистачить запасу."""
    if payload["decision"] != 1:
        return {}
    pid = payload["project_id"]
    rows, words = _rows(s, pid), answer_checks(s, pid)
    out = {"for": [], "against": [], "margins": []}
    for x in rows[:8]:
        e = x.extra or {}
        item = {"title": x.title, "text": x.claim, "level": x.level, "level_label": x.level_label, "people": x.n_respondents, "kind": x.claim_kind,
                "only_words": (e.get("ceiling") or {}).get("only_words", True), "quotes": [{"quote": q["quote"], "who": q["respondent"]} for q in x.evidence[:2]]}
        if x.level >= 2:
            out["for"].append(item)
        if x.counter_evidence:
            out["against"].append({**item, "text": f"Про «{x.title}» кажуть і протилежне", "people": len({c["respondent"] for c in x.counter_evidence}),
                                   "quotes": [{"quote": q["quote"], "who": q["respondent"]} for q in x.counter_evidence[:2]]})
        m = e.get("margin") or {}
        if x.level >= 2 and m.get("people"):
            out["margins"].append({"title": x.title, "text": f"Висновок стане слабшим, якщо помилилися {_people(m['people'])} із {m['of']}."})
    if (i := words["intent"]) and i["margin"]["low"]:
        m = i["margin"]
        out["margins"].insert(0, {"title": "Намір купити", "text":
                                  f"«Куплю» сказали {i['all']['k']} з {i['all']['n']}. " + (
                                      f"Щоб вистачило {i['needed']:.0%} покупців, слова має дотримати хоча б кожен {m['one_in']}-й." if m["one_in"] and m["one_in"] > 1 else
                                      "Щоб вистачило покупців, слова мають дотримати майже всі." if m["holds"] else
                                      f"Навіть якщо всі дотримають слова, {i['needed']:.0%} покупців може не набратися.")})
    for x in rows:
        if x.claim_kind == FUTURE and (x.extra or {}).get("words_level", 1) >= 2 and (x.extra or {}).get("ceiling", {}).get("only_words", True):
            out["against"].append({"title": x.title, "text": "Це лише обіцянка. Жодного вчинку за нею ще немає.", "level": x.level, "level_label": x.level_label,
                                   "people": x.n_respondents, "kind": x.claim_kind, "only_words": True, "quotes": []})
    return out


def _people(n: int) -> str:
    return "одна людина" if n == 1 else f"{n} людини" if n % 10 in (2, 3, 4) and n % 100 not in (12, 13, 14) else f"{n} людей"


def assumption_queue(s: Session, project_id: int) -> list[dict]:
    """Що перевіряти першим: важливе й нічим не підперте. Поруч те, що люди вже сказали."""
    rows = {x.key: x for x in _rows(s, project_id)}
    checks = {h.hypothesis_id: h for h in s.scalars(select(HypothesisCheckRow).where(HypothesisCheckRow.project_id == project_id))}
    out = []
    for h in (get_plan(s, project_id) or {}).get("hypotheses", []):
        c = checks.get(h["id"])
        near = [rows[k] for k in (c.signal_keys if c else []) if k in rows]
        level = max((x.level for x in near), default=1) if c and c.status == "supported" else 1
        importance = int(h.get("importance") or 2)
        out.append({"id": h["id"], "text": h["text"], "from": h.get("from", ""), "wrong_if": h.get("wrong_if", ""), "importance": importance, "level": level, "status": c.status if c else "open",
                    "explanation": c.explanation if c else "", "priority": assumption_priority(importance, level),
                    "heard": [{"key": x.key, "claim": x.claim, "level_label": x.level_label, "kind": x.claim_kind, "people": x.n_respondents,
                               "best_rung": (x.extra or {}).get("ceiling", {}).get("best_rung", 0),
                               "for": [{"quote": e["quote"], "who": e["respondent"]} for e in x.evidence[:2]],
                               "against": [{"quote": e["quote"], "who": e["respondent"]} for e in x.counter_evidence[:2]]} for x in near]})
    return sorted(out, key=lambda h: (-h["priority"], h["id"]))


answer("JourneyFacts", facts)
answer("JourneyTexts", texts)
answer("JourneyEvidence", evidence)
