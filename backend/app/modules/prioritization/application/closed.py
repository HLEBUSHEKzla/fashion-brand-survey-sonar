"""Закриті питання анкети: розподіли, ціни і перевірка критеріїв гіпотез.

Модель перекладає критерій у формулу, не бачачи відповідей. Рахує і виносить вердикт код.
"""
import json
from collections import Counter

import numpy as np
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.ingestion.api import data_quality, respondents
from app.modules.llm.api import get_gateway
from app.modules.methods.api import benjamini_hochberg, criteria, fisher_exact, van_westendorp, wilson_interval
from app.modules.prioritization.infrastructure.models import HypothesisCheckRow
from app.modules.survey_plan.api import get_plan, question_index
from app.shared.prompts import load_prompt

CLOSED = ("single", "multi", "likert", "price")
PSM = ("too_cheap", "cheap", "expensive", "too_expensive")
EXCLUDE = {"duplicate": "повторна анкета", "attention": "не пройдено питання на уважність"}


class Metric(BaseModel):
    measure: str = Field(description="share | max_share | min_share | mean | median | psm_pmc | psm_pme | psm_opp")
    question_id: str = ""
    options: list[str] = []
    filter_question_id: str = ""
    filter_options: list[str] = []


class Condition(BaseModel):
    left: Metric
    op: str = Field(description=">= | > | <= | <")
    value: float | None = None
    metric: Metric | None = None
    factor: float = 1.0


class Group(BaseModel):
    logic: str = Field(description="all | any")
    conditions: list[Condition]


class Formula(BaseModel):
    hypothesis_id: str
    support: Group
    refute: Group
    not_countable: str = Field(default="", description="частина критерію, яку цифрами не перевірити")


class FormalizeOut(BaseModel):
    items: list[Formula]


def _forms(s: Session, project_id: int, with_codes: bool = False) -> tuple[list[dict], list[dict], dict[str, dict]]:
    questions = question_index(get_plan(s, project_id))
    flags = {r["code"]: [f["kind"] for f in r["flags"]] for r in data_quality(s, project_id, questions)["respondents"]}
    rows, excluded = [], []
    for r in respondents(s, project_id):
        if r["source_type"] != "form":
            continue
        why = next((k for k in flags.get(r["code"], []) if k in EXCLUDE), None)
        if why:
            excluded.append({"code": r["code"], "reason": EXCLUDE[why]})
        else:
            rows.append({"code": r["code"], "answers": r["answers"]} if with_codes else r["answers"])
    return rows, excluded, questions


def _psm(rows: list[dict], questions: dict[str, dict]) -> dict | None:
    ids = [next((q for q, m in questions.items() if m.get("method") == f"van_westendorp_{p}"), None) for p in PSM]
    if None in ids:
        return None
    full = [v for v in ([criteria.number(r.get(q)) for q in ids] for r in rows) if None not in v]
    ok = [v for v in full if v == sorted(v)]  # ціни мають зростати від «підозріло дешево» до «надто дорого»
    if len(ok) < criteria.MIN_GROUP:
        return {"n": len(ok), "skipped": len(full) - len(ok)}
    arr = np.array(ok)
    res = van_westendorp(*arr.T)
    rng = np.random.default_rng(42)
    boot = [van_westendorp(*arr[rng.integers(0, len(arr), len(arr))].T) for _ in range(300)]
    out = {"n": len(ok), "skipped": len(full) - len(ok)}
    for p in ("pmc", "pme", "opp"):
        xs = [x for x in (getattr(b, p) for b in boot) if x is not None]
        out[p] = getattr(res, p)
        out[f"{p}_ci"] = [float(np.percentile(xs, 2.5)), float(np.percentile(xs, 97.5))] if xs else None
    return out


def closed_summary(s: Session, project_id: int) -> dict:
    """Розподіл відповідей на кожне закрите питання з інтервалами."""
    rows, excluded, questions = _forms(s, project_id)
    out = []
    for qid, q in questions.items():
        if q.get("type") not in CLOSED or q.get("method") == "attention_check":
            continue
        answered = [r for r in rows if str(r.get(qid, "")).strip()]
        if not answered:
            continue
        item = {"id": qid, "text": q["text"], "type": q["type"], "n": len(answered), "options": []}
        if q["type"] in ("single", "multi"):
            options = q.get("options") or sorted({x for r in answered for x in criteria.chosen(r[qid])})
        elif q["type"] == "likert":
            scale = q.get("scale") or {}
            options = [str(i) for i in range(int(scale.get("min", 1)), int(scale.get("max", 5)) + 1)]
        else:
            options = []
        for o in options:
            k = sum(criteria.picks(r[qid], [o]) for r in answered)
            low, high = wilson_interval(k, len(answered))
            item["options"].append({"option": o, "k": k, "share": k / len(answered), "low": low, "high": high})
        if q["type"] in ("likert", "price"):
            item["mean"] = criteria.average(answered, qid, "mean").value
            item["median"] = criteria.average(answered, qid, "median").value
        out.append(item)
    return {"n": len(rows), "excluded": excluded, "questions": out, "psm": _psm(rows, questions) if out else None}


FDR = 0.1  # очікувана частка хибних серед показаних різниць


def _binary(questions: dict[str, dict], rows: list[dict]) -> list[tuple[str, str, list[bool | None]]]:
    """Кожен варіант відповіді як так/ні, шкала як «4–5 проти решти»."""
    out = []
    for qid, q in questions.items():
        if q.get("type") not in ("single", "multi", "likert") or q.get("method") == "attention_check":
            continue
        # верх шкали — її останні дві поділки з п'яти, для 0–10 це 8–10
        high = int((q.get("scale") or {}).get("max", 5))
        top = [str(i) for i in range(high - high // 5, high + 1)]
        choices = [(f"оцінка {top[0]}–{top[-1]}", top)] if q["type"] == "likert" else [(o, [o]) for o in q.get("options") or []]
        for label, options in choices:
            out.append((qid, label, [criteria.picks(r[qid], options) if str(r.get(qid, "")).strip() else None for r in rows]))
    return out


def planned_split(s: Session, project_id: int) -> str | None:
    """Питання, за яким команда збиралася порівнювати людей: позначене в плані або вжите в критеріях гіпотез.

    Розріз має бути обраний до даних. Якщо перебирати всі підряд, щось «знайдеться» і випадково.
    """
    questions = question_index(get_plan(s, project_id))
    marked = next((qid for qid, q in questions.items() if q.get("segment")), None)
    used = Counter(g for row in s.scalars(select(HypothesisCheckRow).where(HypothesisCheckRow.project_id == project_id))
                   for g in (row.numbers or {}).get("groups", []))
    return marked or (used.most_common(1)[0][0] if used else None)


def group_contrasts(s: Session, project_id: int, by: str | None = None) -> dict:
    """Чим група, що дала певну відповідь, відрізняється від решти анкет."""
    rows, _, questions = _forms(s, project_id)
    items = _binary(questions, rows)
    splits = [(qid, label, v) for qid, label, v in items if questions[qid]["type"] == "single"
              and min(sum(x is True for x in v), sum(x is False for x in v)) >= criteria.MIN_GROUP]
    found = []
    for gq, glabel, group in splits:
        if by and gq != by:
            continue
        for qid, label, v in items:
            if qid == gq:
                continue
            inside = [x for x, g in zip(v, group) if g is True and x is not None]
            rest = [x for x, g in zip(v, group) if g is False and x is not None]
            # варіант, який обрали одиниці або майже всі, порівнювати нема чого
            if min(len(inside), len(rest)) < criteria.MIN_GROUP or not 3 <= sum(inside) + sum(rest) <= len(inside) + len(rest) - 3:
                continue
            found.append({"by": gq, "group": glabel, "question": qid, "text": questions[qid]["text"], "option": label,
                          "k": sum(inside), "n": len(inside), "rest_k": sum(rest), "rest_n": len(rest),
                          "p": fisher_exact(sum(inside), len(inside), sum(rest), len(rest))})
    for f, q in zip(found, benjamini_hochberg([f["p"] for f in found])):
        f["q"] = q
    seen, questions_by = set(), []
    for gq, _, _ in splits:
        if gq not in seen:
            seen.add(gq)
            questions_by.append({"id": gq, "text": questions[gq]["text"]})
    shown = sorted((f for f in found if f["q"] <= FDR), key=lambda f: f["p"])
    return {"by": questions_by, "split": by, "tested": len(found), "fdr": FDR, "differences": shown}


def closed_digest(s: Session, project_id: int) -> str:
    """Стислий виклад для промптів: лише цифри, без тлумачення."""
    data = closed_summary(s, project_id)
    lines = []
    for q in data["questions"]:
        opts = "; ".join(f"{o['option']}: {o['k']}" for o in q["options"] if o["k"])
        extra = f" середнє {q['mean']:.1f}, медіана {q['median']:g}" if q.get("mean") is not None else ""
        lines.append(f"{q['id']} {q['text']} (відповіли {q['n']}):{extra} {opts}")
    split = planned_split(s, project_id)
    for d in group_contrasts(s, project_id, split)["differences"][:12] if split else []:
        lines.append(f"Різниця груп: «{d['option']}» ({d['question']}) обрали {d['k']} з {d['n']} у групі «{d['group']}» ({d['by']}) "
                     f"і {d['rest_k']} з {d['rest_n']} решти, q = {d['q']:.3f}. Мала вибірка, треба перевірити.")
    p = data["psm"]
    if p and p.get("opp"):
        lines.append(f"Van Westendorp за {p['n']} анкетами: гранична дешевизна {p['pmc'] or 0:.0f}, оптимальна ціна {p['opp']:.0f}, гранична дорожнеча {p['pme'] or 0:.0f} грн")
    return "\n".join(lines)


def formalize(s: Session, project_id: int, run_id: int | None = None) -> dict[str, Formula]:
    plan = get_plan(s, project_id) or {}
    questions = [{k: q.get(k) for k in ("id", "text", "type", "options", "scale", "method") if q.get(k)}
                 for q in plan.get("questions", []) if q.get("type") in CLOSED]
    if not questions or not plan.get("hypotheses"):
        return {}
    system, _ = load_prompt("prioritization", "formalize")
    user = (f"<goals>\n{json.dumps(plan.get('goals', []), ensure_ascii=False, indent=1)}\n</goals>\n"
            f"<questions>\n{json.dumps(questions, ensure_ascii=False, indent=1)}\n</questions>\n"
            f"<hypotheses>\n{json.dumps(plan['hypotheses'], ensure_ascii=False, indent=1)}\n</hypotheses>\nПереклади критерії за схемою.")
    res = get_gateway().run(task="prioritization.formalize", system=system, user=user, schema=FormalizeOut, effort="medium",
                            max_tokens=16000, project_id=project_id, run_id=run_id)
    return {f.hypothesis_id: f for f in res.parsed.items}


def _value(m: Metric, rows: list[dict], psm: dict | None) -> criteria.Value:
    if m.measure.startswith("psm_"):
        point = m.measure.removeprefix("psm_")
        if not psm or psm.get(point) is None:
            return criteria.Value(None, (psm or {}).get("n", 0))
        low, high = psm.get(f"{point}_ci") or (None, None)
        return criteria.Value(psm[point], psm["n"], None, low, high)
    part = criteria.subset(rows, m.filter_question_id or None, m.filter_options)
    if m.measure == "share":
        return criteria.share(part, m.question_id, m.options)
    if m.measure in ("max_share", "min_share"):
        return criteria.extreme_share(part, m.question_id, m.options, m.measure == "max_share")
    if m.measure in ("mean", "median"):
        return criteria.average(part, m.question_id, m.measure)
    return criteria.Value(None, 0)


def _known(m: Metric, questions: dict[str, dict]) -> bool:
    """Формулу з вигаданим питанням чи варіантом не рахуємо."""
    if m.measure.startswith("psm_"):
        return True
    for qid, options in ((m.question_id, m.options), (m.filter_question_id, m.filter_options)):
        if not qid and options:
            return False
        if not qid:
            continue
        q = questions.get(qid)
        if not q or q.get("type") not in CLOSED:
            return False
        have = {str(o).strip().lower() for o in q.get("options") or []}
        if have and not {o.strip().lower() for o in options} <= have:
            return False
    return bool(m.question_id)


def _show(m: Metric, v: criteria.Value) -> str:
    names = {"mean": "середнє", "median": "медіана", "psm_pmc": "гранична дешевизна", "psm_pme": "гранична дорожнеча", "psm_opp": "оптимальна ціна",
             "max_share": "найчастіший варіант", "min_share": "найрідший варіант", "share": "частка"}
    where = m.question_id or "Van Westendorp"
    if m.filter_question_id:
        where += f", група {m.filter_question_id}: {', '.join(m.filter_options)}"
    if v.value is None:
        return f"{names.get(m.measure, m.measure)} ({where}): немає відповідей"
    if m.measure.endswith("share"):
        return f"{names[m.measure]} ({where}) {v.k} з {v.n}, {v.value:.0%} [{v.low:.0%}–{v.high:.0%}]"
    ci = f" [{v.low:.0f}–{v.high:.0f}]" if v.low is not None else ""
    return f"{names.get(m.measure, m.measure)} ({where}) {v.value:.1f}{ci}, відповідей {v.n}".replace(".0,", ",").replace(".0 [", " [")


def check_formula(f: Formula, rows: list[dict], psm: dict | None, questions: dict[str, dict]) -> dict:
    metrics = [m for g in (f.support, f.refute) for c in g.conditions for m in (c.left, c.metric) if m]
    out: dict = {"checks": [], "not_countable": f.not_countable,
                 "groups": sorted({m.filter_question_id for m in metrics if m.filter_question_id in questions})}
    decided = {}
    for side in ("support", "refute"):
        group: Group = getattr(f, side)
        results = []
        for c in group.conditions:
            metrics = [c.left] + ([c.metric] if c.metric else [])
            if not all(_known(m, questions) for m in metrics) or (c.value is None and c.metric is None):
                results.append(None)
                out["checks"].append({"side": side, "text": "умову не вдалося зіставити з питаннями анкети", "result": None, "shaky": False})
                continue
            left = _value(c.left, rows, psm)
            right = _value(c.metric, rows, psm) if c.metric else criteria.Value(c.value, 0)
            ok = criteria.holds(left, c.op, right, c.factor)
            target = _show(c.metric, right) + (f" × {c.factor:.2g}" if c.factor != 1 else "") if c.metric else (
                f"{c.value:.0%}" if c.left.measure.endswith("share") else f"{c.value:g}")
            results.append(ok)
            out["checks"].append({"side": side, "text": f"{_show(c.left, left)} {c.op} {target}", "result": ok,
                                  "shaky": ok is not None and criteria.shaky(left, right, c.factor),
                                  "small": ok is None and (left.n < criteria.MIN_GROUP or 0 < right.n < criteria.MIN_GROUP)})
        decided[side] = criteria.combine(results, group.logic)
    out["verdict"] = criteria.verdict(decided["support"], decided["refute"]) if out["checks"] else "none"
    sides = {"supported": "support", "contradicted": "refute"}
    side = sides.get(out["verdict"])
    out["shaky"] = bool(side) and any(c["shaky"] for c in out["checks"] if c["side"] == side)
    return out


def check_hypotheses(s: Session, project_id: int, run_id: int | None = None) -> dict[str, dict]:
    rows, _, questions = _forms(s, project_id)
    if len(rows) < criteria.MIN_GROUP or not any(set(r) & {q for q, m in questions.items() if m.get("type") in CLOSED} for r in rows):
        return {}
    psm = _psm(rows, questions)
    return {hid: check_formula(f, rows, psm, questions) for hid, f in formalize(s, project_id, run_id).items()}
