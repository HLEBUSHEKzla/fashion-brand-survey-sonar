"""Чи можна вірити словам: впевненість, повтор, дві версії запитання, купівлі проти намірів, запас міцності.

Модель тут не потрібна. Усе рахується з відповідей на закриті запитання.
"""
import re

from sqlalchemy.orm import Session

from app.modules.ingestion.api import data_quality, respondents, suspicious
from app.modules.methods.api import corrected_price, criteria, intent_margin, param, question_versions, repeat_agreement, wilson_interval
from app.modules.prioritization.application.closed import EXCLUDE, _psm
from app.modules.survey_plan.api import BOUGHT, get_plan, question_index
from app.shared.events import collect
from app.shared.revision import until_written

SURE = param("certainty_filter", "min_certainty")
NEEDED = 0.05  # частка покупців, якої досить, доки команда не сказала іншої
YES = re.compile(r"^(так|швидше так|скоріше так|точно так|куплю|замовлю|yes)\b", re.I)


def _find(questions: dict[str, dict], *methods: str) -> str | None:
    return next((qid for qid, q in questions.items() if q.get("method") in methods), None)


def _positive(q: dict) -> list[str]:
    return q.get("positive") or [o for o in q.get("options") or [] if YES.search(o.strip())]


def _share(k: int, n: int) -> dict:
    low, high = wilson_interval(k, n) if n else (0.0, 0.0)
    return {"k": k, "n": n, "share": k / n if n else None, "low": low, "high": high}


@until_written
def answer_checks(s: Session, project_id: int, needed: float | None = None) -> dict:
    """Сім перевірок слів. Чого не питали, того й немає: порожнє значення означає «ще не перевіряли»."""
    questions = question_index(get_plan(s, project_id))
    quality = {r["code"]: r["flags"] for r in data_quality(s, project_id, questions)["respondents"]}
    copies = {code for code, flags in quality.items() if any(f["kind"] == "duplicate" for f in flags)}
    doubtful = sorted(code for code, flags in quality.items() if suspicious(flags))
    forms = [r for r in respondents(s, project_id) if r["source_type"] == "form" and r["code"] not in copies]
    clean = [r for r in forms if not any(f["kind"] in EXCLUDE for f in quality.get(r["code"], []))]
    out = {"forms": len(forms), "doubtful": [{"code": c, "notes": [f["note"] for f in quality[c]]} for c in doubtful],
           "intent": None, "without_doubtful": None, "repeat": None, "versions": [], "price": None, "early": []}
    out["intent"] = _intent(questions, clean, needed or NEEDED)
    trusted = [r for r in clean if r["code"] not in doubtful]
    out["without_doubtful"] = _intent(questions, trusted, needed or NEEDED) if out["intent"] and len(trusted) < len(clean) else None
    out["repeat"] = _repeat(questions, clean)
    out["versions"] = _versions(questions, clean)
    psm = _psm([r["answers"] for r in clean], questions)
    if psm and psm.get("opp"):
        out["price"] = {"named": psm["opp"], "corrected": corrected_price(psm["opp"]), "low": psm.get("pmc"), "high": psm.get("pme"), "n": psm["n"],
                        "bias": param("hypothetical_bias", "bias")}
    out["early"] = _early(questions, clean, out)
    if out["intent"]:
        # скільки обіцянок справджується саме у ваших людей: це замінює чужі середні числа
        kept = next((x for x in collect(s, "OwnCorrection", {"project_id": project_id})), None)
        all_ = out["intent"]["all"]
        out["intent"]["own"] = {**kept, "from": all_["share"] * kept["low"], "to": all_["share"] * kept["high"], "likely": all_["share"] * kept["share"]} if kept else None
    return out


def _intent(questions: dict[str, dict], forms: list[dict], needed: float) -> dict | None:
    qid = _find(questions, "intent")
    if not qid:
        return None
    yes = _positive(questions[qid])
    asked = [r for r in forms if str(r["answers"].get(qid, "")).strip()]
    promised = [r for r in asked if criteria.picks(r["answers"][qid], yes)]
    if len(asked) < criteria.MIN_GROUP:
        return None
    out = {"question": questions[qid]["text"], "all": _share(len(promised), len(asked)), "sure": None, "fans_not_buyers": 0, "bought_known": 0,
           "needed": needed, "margin": intent_margin(len(promised), len(asked), needed), "margin_sure": None}
    cid = _find(questions, "certainty")
    if cid:
        rated = [r for r in promised if criteria.number(r["answers"].get(cid)) is not None]
        if rated:
            sure = sum(criteria.number(r["answers"][cid]) >= SURE for r in rated)
            out["sure"] = {**_share(sure, len(asked)), "rated": len(rated)}
            out["margin_sure"] = intent_margin(sure, len(asked), needed)
    bid = _find(questions, "bought")
    if bid:
        known = [r for r in promised if str(r["answers"].get(bid, "")).strip()]
        out["bought_known"] = len(known)
        out["fans_not_buyers"] = sum(not criteria.picks(r["answers"][bid], questions[bid].get("positive") or list(BOUGHT)) for r in known)
    return out


def _early(questions: dict[str, dict], forms: list[dict], out: dict) -> list[str]:
    """Запитали, але відповідей ще мало. Числа не показуємо, а пишемо, скількох бракує."""
    said = lambda qid: sum(bool(str(r["answers"].get(qid, "")).strip()) for r in forms)  # noqa: E731
    notes = []
    if (qid := _find(questions, "intent")) and not out["intent"]:
        notes.append(f"Скільки «куплю» справжні: відповіли {said(qid)}, треба хоча б {criteria.MIN_GROUP}.")
    if (qid := _find(questions, "repeat")) and not out["repeat"]:
        notes.append(f"Чи скажуть те саме вдруге: відповіли {said(qid)}, треба хоча б {param('repeat_answers', 'min_pairs')}.")
    if _find(questions, "van_westendorp_cheap") and not (out["price"] or {}).get("named") and forms:
        notes.append(f"Межі ціни: чотири ціни без суперечностей мають назвати хоча б {criteria.MIN_GROUP} людей.")
    done = {v["id"] for v in out["versions"]}
    notes += [f"Дві версії запитання «{q['text']}»: кожну мають побачити хоча б {param('split_ballot', 'min_group')} людей."
              for qid, q in questions.items() if q.get("text_b") and qid not in done and forms]
    return notes


def _repeat(questions: dict[str, dict], forms: list[dict]) -> dict | None:
    rid = _find(questions, "repeat")
    first = questions[rid].get("of") if rid else None
    if not first or first not in questions:
        return None
    yes_first, yes_again = _positive(questions[first]), _positive(questions[rid])
    pairs = [(criteria.picks(r["answers"][first], yes_first), criteria.picks(r["answers"][rid], yes_again)) for r in forms
             if str(r["answers"].get(first, "")).strip() and str(r["answers"].get(rid, "")).strip()]
    res = repeat_agreement([a for a, _ in pairs], [b for _, b in pairs])
    return {"question": questions[first]["text"], **res} if res else None


def _versions(questions: dict[str, dict], forms: list[dict]) -> list[dict]:
    out = []
    for qid, q in questions.items():
        if not q.get("text_b"):
            continue
        yes = _positive(q) or (q.get("options") or [])[:1]
        groups = {v: [criteria.picks(r["answers"][qid], yes) for r in forms if (r["versions"] or {}).get(qid) == v and str(r["answers"].get(qid, "")).strip()]
                  for v in ("A", "B")}
        res = question_versions(sum(groups["A"]), len(groups["A"]), sum(groups["B"]), len(groups["B"]))
        if res:
            out.append({"id": qid, "text_a": q["text"], "text_b": q["text_b"], **res, "n_a": len(groups["A"]), "n_b": len(groups["B"])})
    return out
