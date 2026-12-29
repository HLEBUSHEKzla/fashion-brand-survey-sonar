"""Зв'язки між відповідями: хто відповів так на одне, частіше відповідає так і на інше.

Це карта здогадів, а не фактів. Перевіряємо всі пари одразу, тому частина збігів неминуча: поправка Бенджаміні —
Хохберга лишає в списку не більше десятої частини випадкових. Зв'язок не каже, що є причиною чого.
Стиль одягу стоїть окремо й першим: з нього команда робить і речі, і вигляд бренду.
"""
from itertools import combinations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.methods.api import benjamini_hochberg, criteria, fisher_exact, param
from app.modules.prioritization.application.closed import FDR, _binary, _forms
from app.modules.prioritization.infrastructure.models import SignalRow
from app.modules.survey_plan.api import is_style
from app.shared.revision import until_written

SHOWN = 30
WEAK, WEAK_SHOWN = 0.05, 3  # збіг, який не пройшов поправки: показуємо окремо, по кілька, щоб було про що спитати ще
ASIDE = ("repeat", "attention_check")  # те саме запитання вдруге й перевірка уваги нічого не кажуть про людей


def _themes(s: Session, project_id: int) -> list[tuple[str, str, set[str]]]:
    """Теми з розповідей теж беруть участь: хто про це говорив, а хто ні. Мовчання не заперечення, тож це слабший знак."""
    out = []
    for x in s.scalars(select(SignalRow).where(SignalRow.project_id == project_id)):
        if (x.review or {}).get("status") != "rejected":
            out.append((x.key, x.title, set((x.extra or {}).get("people", []))))
    return out


@until_written
def links(s: Session, project_id: int) -> dict:
    rows, _, questions = _forms(s, project_id, with_codes=True)
    items = [{"q": qid, "option": label, "text": questions[qid]["text"], "style": is_style(questions[qid]), "said": False, "v": v}
             for qid, label, v in _binary(questions, [r["answers"] for r in rows]) if questions[qid].get("method") not in ASIDE]
    codes = [r["code"] for r in rows]
    items += [{"q": key, "option": title, "text": "тема розповідей", "style": False, "said": True, "v": [c in people for c in codes]}
              for key, title, people in _themes(s, project_id)]
    low = param("answer_links", "min_group")
    usable = [i for i in _no_mirrors(items) if min(sum(x is True for x in i["v"]), sum(x is False for x in i["v"])) >= low]
    found = []
    for a, b in combinations(usable, 2):
        if a["q"] == b["q"] or (a["said"] and b["said"]):
            continue
        pairs = [(x, y) for x, y in zip(a["v"], b["v"]) if x is not None and y is not None]
        inside, rest = [y for x, y in pairs if x], [y for x, y in pairs if not x]
        if min(len(inside), len(rest)) < low:
            continue
        found.append({"a": _side(a), "b": _side(b), "k": sum(inside), "n": len(inside), "rest_k": sum(rest), "rest_n": len(rest),
                      "gap": sum(inside) / len(inside) - sum(rest) / len(rest), "style": a["style"] or b["style"],
                      "p": fisher_exact(sum(inside), len(inside), sum(rest), len(rest))})
    for f, q in zip(found, benjamini_hochberg([f["p"] for f in found])):
        f["q"] = q
    real = [f for f in found if f["q"] <= FDR]
    weak = [f for f in found if f["q"] > FDR and f["p"] <= WEAK]
    for f in real + weak:
        if f["style"] and not f["a"]["style"]:  # стиль завжди ліворуч: «хто вдягається так, той…»
            _turn(f)
        f["direction"] = "частіше" if f["gap"] > 0 else "рідше"
        f["maybe"] = _other_reasons(f)
    real.sort(key=lambda f: (not f["style"], f["p"]))
    weak.sort(key=lambda f: f["p"])
    styled = [f for f in found if f["style"]]
    return {"people": len(rows), "tested": len(found), "fdr": FDR, "min_group": low, "links": real[:SHOWN],
            "weak": [f for f in weak if f["style"]][:WEAK_SHOWN] + [f for f in weak if not f["style"]][:WEAK_SHOWN],
            "style_tested": len(styled), "style_weak": sum(f["style"] for f in weak), "more": max(0, len(real) - SHOWN),
            "has_style": any(i["style"] for i in items), "by_chance": round(len(real) * FDR, 1), "all_by_chance": round(len(found) * 0.05)}


def _no_mirrors(items: list[dict]) -> list[dict]:
    """У запитанні «так / ні» друга відповідь лише віддзеркалює першу, тож удвічі перевіряти її не треба."""
    out = []
    for i in items:
        turned = [None if x is None else not x for x in i["v"]]
        if not any(o["q"] == i["q"] and o["v"] == turned for o in out):
            out.append(i)
    return out


def _side(i: dict) -> dict:
    return {k: i[k] for k in ("q", "option", "text", "style", "said")}


def _turn(f: dict) -> None:
    """Переставляє сторони зв'язку. Частки рахуються заново: «серед стильних» і «серед тих, хто купує» — різні частки."""
    both, a_only, b_only = f["k"], f["n"] - f["k"], f["rest_k"]
    none = f["rest_n"] - f["rest_k"]
    f["a"], f["b"] = f["b"], f["a"]
    f["k"], f["n"], f["rest_k"], f["rest_n"] = both, both + b_only, a_only, a_only + none
    f["gap"] = f["k"] / f["n"] - f["rest_k"] / f["rest_n"]


def _other_reasons(f: dict) -> list[str]:
    """Чим іще це може пояснюватися. Щоб перелік не підказував відповіді, він однаковий для всіх зв'язків."""
    out = ["збіг: перевірено багато пар", "спільна причина: вік, гроші або звідки ці люди прийшли"]
    if f["a"]["said"] or f["b"]["said"]:
        out.append("про тему просто не згадали, хоча вона їх стосується")
    return out


def style_groups(s: Session, project_id: int) -> list[dict]:
    """Скільки людей у кожному стилі. Показуємо навіть тоді, коли зв'язків немає."""
    rows, _, questions = _forms(s, project_id)
    return [{"option": label, "k": sum(x is True for x in v), "n": sum(x is not None for x in v)}
            for qid, label, v in _binary(questions, rows) if is_style(questions[qid])]
