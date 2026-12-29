"""Хто з опитаних «наші» і чим вони відрізняються.

Ознаки обирає команда, Сонар лише показує, що від цього вибору змінюється. Головна небезпека тут — коло:
відібрати тих, кому подобається ідея, і зробити висновок, що ідея подобається. Тому за ставленням до ідеї людей
відбирати не можна, результат показано за кількома способами відбору, а ознаки, обрані після відповідей,
лишаються здогадом, доки їх не підтвердять нові люди. Рівень доказовості від вибору не змінюється.
"""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.ingestion.api import respondents
from app.modules.methods.api import CORE, NEAR, OTHER, UNKNOWN, benjamini_hochberg, criteria, fisher_exact, membership, param, people_to_reach
from app.modules.prioritization.application.behavior import tests_of
from app.modules.prioritization.application.closed import FDR, _binary, _forms
from app.modules.prioritization.application.links import _no_mirrors, _themes
from app.modules.prioritization.application.words import _find, _positive, _share
from app.modules.prioritization.infrastructure.models import AudienceChoiceRow
from app.modules.survey_plan.api import get_plan, is_reaction, question_index
from app.shared.events import collect
from app.shared.revision import until_written

POSITIONS = {
    "many": "для багатьох",
    "niche": "для вузького кола",
    "other": "альтернатива звичному",
    "author": "авторський, висока мода",
}
MAX_SIGNS = 4  # що більше ознак, то легше підібрати їх під бажану відповідь і то менше людей лишається


def rows_of(s: Session, project_id: int) -> list[AudienceChoiceRow]:
    return list(s.scalars(select(AudienceChoiceRow).where(AudienceChoiceRow.project_id == project_id).order_by(AudienceChoiceRow.id)))


def current(s: Session, project_id: int) -> AudienceChoiceRow | None:
    rows = rows_of(s, project_id)
    return rows[-1] if rows else None


def _choices(questions: dict[str, dict]) -> list[dict]:
    """За чим можна впізнати своїх: ситуація, звички, стиль, вік. Ставлення до ідеї сюди не входить."""
    out: dict[str, dict] = {}
    for qid, label, _ in _binary(questions, []):
        if not is_reaction(questions[qid]):
            out.setdefault(qid, {"q": qid, "text": questions[qid]["text"], "options": []})["options"].append(label)
    return list(out.values())


def choose(s: Session, project_id: int, position: str, signs: list[dict], reason: str, by: str) -> None:
    questions = question_index(get_plan(s, project_id))
    allowed = {c["q"]: c["options"] for c in _choices(questions)}
    if position and position not in POSITIONS:
        raise ValueError("Виберіть, для кого бренд, із переліку")
    clean = []
    for x in signs:
        if x["q"] in questions and x["q"] not in allowed:
            raise ValueError("За ставленням до вашої ідеї чи до вас людей відбирати не можна: тоді вийде, що ідея подобається всім вашим. Оберіть ситуацію, звичку або стиль")
        options = [o for o in allowed.get(x["q"], []) if o in x["options"]]
        if not options:
            raise ValueError("Виберіть відповідь, за якою впізнаєте своїх")
        if x["q"] in {c["q"] for c in clean}:
            raise ValueError("Одне запитання може бути лише однією ознакою")
        clean.append({"q": x["q"], "options": options, "must": bool(x.get("must"))})
    if len(clean) > MAX_SIGNS:
        raise ValueError(f"Досить {MAX_SIGNS} ознак. Що їх більше, то легше підібрати потрібну відповідь")
    last = current(s, project_id)
    if last and (last.position, last.signs) == (position, clean):
        last.reason = reason.strip()
    else:
        known = [r["code"] for r in respondents(s, project_id) if r["source_type"] == "form"]
        s.add(AudienceChoiceRow(project_id=project_id, position=position, signs=clean, reason=reason.strip(), known=known, by=by))
    s.commit()


def _marks(signs: list[dict], questions: dict[str, dict], answers: list[dict]) -> list[list[bool | None]]:
    """Для кожної людини: чи збіглася кожна ознака. Немає відповіді — None."""
    options = {(q, label): v for q, label, v in _binary(questions, answers)}
    out = []
    for i in range(len(answers)):
        row = []
        for x in signs:
            got = [options[(x["q"], o)][i] for o in x["options"] if (x["q"], o) in options]
            row.append(None if not got or all(g is None for g in got) else any(g is True for g in got))
        out.append(row)
    return out


def _split(signs: list[dict], questions: dict[str, dict], answers: list[dict]) -> list[str]:
    if not signs:
        return [UNKNOWN] * len(answers)
    return [membership(m, [x["must"] for x in signs])[0] for m in _marks(signs, questions, answers)]


@until_written
def groups_by_code(s: Session, project_id: int) -> dict[str, str]:
    """Код людини → core | near | other | unknown. Порожньо, якщо ознак ще не обрали."""
    row = current(s, project_id)
    if row is None or not row.signs:
        return {}
    rows, _, questions = _forms(s, project_id, with_codes=True)
    return dict(zip([r["code"] for r in rows], _split(row.signs, questions, [r["answers"] for r in rows])))


def our_codes(s: Session, project_id: int) -> set[str]:
    return {c for c, g in groups_by_code(s, project_id).items() if g in (CORE, NEAR)}


@until_written
def ours(s: Session, project_id: int) -> dict:
    history = rows_of(s, project_id)
    row = history[-1] if history else None
    rows, _, questions = _forms(s, project_id, with_codes=True)
    after = [h for h in history if h.signs and h.known]
    out = {"positions": POSITIONS, "position": row.position if row else "", "signs": row.signs if row else [], "reason": row.reason if row else "",
           "choices": _choices(questions), "max_signs": MAX_SIGNS, "forms": len(rows), "ready": False, "chosen_before": bool(row and not row.known),
           "changes": len(after), "count": None, "different": None, "idea": None, "new": None, "reach": None}
    if row is None or not row.signs or not rows:
        return out
    codes, answers = [r["code"] for r in rows], [r["answers"] for r in rows]
    group = _split(row.signs, questions, answers)
    mine = [None if g == UNKNOWN else g in (CORE, NEAR) for g in group]
    kinds = {r["code"]: r["audience"] for r in respondents(s, project_id)}
    strangers = [m for c, m in zip(codes, mine) if m is not None and kinds.get(c) == "strangers"]
    few = param("audience_fit", "min_people")
    n = sum(m is True for m in mine)
    out.update(ready=True, few=n < few, min_people=few,
               count={"core": group.count(CORE), "near": group.count(NEAR), "other": group.count(OTHER), "unknown": group.count(UNKNOWN), "ours": n,
                      "known_us": sum(m is True and kinds.get(c) == "own" for c, m in zip(codes, mine)),
                      "strangers": _share(sum(strangers), len(strangers)) if len(strangers) >= few else None},
               who=sorted(c for c, m in zip(codes, mine) if m), different=_different(s, project_id, row.signs, questions, codes, answers, mine),
               idea=_idea(row.signs, questions, answers, group, mine), new=_new(row, questions, codes, answers, mine))
    out["reach"] = _reach(s, project_id, out["count"]["strangers"])
    return out


def _different(s: Session, project_id: int, signs: list[dict], questions: dict, codes: list[str], answers: list[dict], mine: list[bool | None]) -> dict:
    """Чи справді ці люди інші. Самі ознаки не порівнюємо: за ними й відбирали."""
    low, chosen = param("answer_links", "min_group"), {x["q"] for x in signs}
    items = [{"q": q, "option": label, "text": questions[q]["text"], "said": False, "v": v} for q, label, v in _binary(questions, answers)
             if q not in chosen and questions[q].get("method") not in ("repeat", "attention_check")]
    items = _no_mirrors(items) + [{"q": k, "option": t, "text": "тема розповідей", "said": True, "v": [c in who for c in codes]} for k, t, who in _themes(s, project_id)]
    found = []
    for i in items:
        a = [x for x, m in zip(i["v"], mine) if m is True and x is not None]
        b = [x for x, m in zip(i["v"], mine) if m is False and x is not None]
        if min(len(a), len(b)) < low or not 3 <= sum(a) + sum(b) <= len(a) + len(b) - 3:
            continue
        found.append({k: i[k] for k in ("q", "option", "text", "said")} | {"k": sum(a), "n": len(a), "rest_k": sum(b), "rest_n": len(b),
                                                                         "gap": sum(a) / len(a) - sum(b) / len(b), "p": fisher_exact(sum(a), len(a), sum(b), len(b))})
    for f, q in zip(found, benjamini_hochberg([f["p"] for f in found])):
        f["q_value"] = q
    real = sorted((f for f in found if f["q_value"] <= FDR), key=lambda f: f["p"])
    weak = sorted((f for f in found if f["q_value"] > FDR and f["p"] <= 0.05), key=lambda f: f["p"])
    return {"tested": len(found), "found": real[:8], "weak": weak[:3]}


def _idea(signs: list[dict], questions: dict, answers: list[dict], group: list[str], mine: list[bool | None]) -> dict | None:
    """Чи хочуть ідею «наші» більше за решту, і чи стоїть це, коли ознаки трохи змінити."""
    qid = _find(questions, "intent")
    if not qid:
        return None
    yes = _positive(questions[qid])
    said = [criteria.picks(a[qid], yes) if str(a.get(qid, "")).strip() else None for a in answers]
    pick = lambda want: [x for x, w in zip(said, want) if w is True and x is not None]  # noqa: E731
    a, b = pick(mine), [x for x, m in zip(said, mine) if m is False and x is not None]
    if not a or not b:
        return None
    low = param("answer_links", "min_group")
    ways = [("як обрали", mine), ("лише ті, в кого збіглося все", [g == CORE for g in group])]
    if len(signs) > 1:
        for x in signs:
            less = _split([y for y in signs if y is not x], questions, answers)
            ways.append((f"без ознаки «{questions[x['q']]['text'].rstrip('?. ')}»", [g in (CORE, NEAR) for g in less]))
    other = [{"way": name, **_share(sum(v), len(v))} for name, want in ways if len(v := pick(want)) >= low]
    p = fisher_exact(sum(a), len(a), sum(b), len(b))
    gap = sum(a) / len(a) - sum(b) / len(b)
    return {"question": questions[qid]["text"], "ours": _share(sum(a), len(a)), "rest": _share(sum(b), len(b)), "p": p, "gap": gap,
            # «помітно» лише тоді, коли різниця більша за звичайний випадковий розкид
            "state": "few" if min(len(a), len(b)) < low else "more" if gap > 0 and p <= 0.05 else "less" if gap < 0 and p <= 0.05 else "same",
            "ways": other, "from": min((w["share"] for w in other), default=None), "to": max((w["share"] for w in other), default=None)}


def _new(row: AudienceChoiceRow, questions: dict, codes: list[str], answers: list[dict], mine: list[bool | None]) -> dict:
    """Люди, чиї відповіді прийшли вже після вибору ознак. Лише вони можуть його підтвердити."""
    known, need = set(row.known or []), param("audience_fit", "min_people")
    fresh = [(a, m) for c, a, m in zip(codes, answers, mine) if c not in known]
    n = sum(m is True for _, m in fresh)
    return {"people": len(fresh), "ours": n, "needed": need, "enough": n >= need}


def _reach(s: Session, project_id: int, share: dict | None) -> dict | None:
    """Скільки людей треба, щоб продати стільки, скільки просить бізнес-план. Без оплаченого вчинку частку покупців не вигадуємо."""
    units = next((x["units"] for x in collect(s, "SalesNeeded", {"project_id": project_id}) if x.get("units")), None)
    if not units:
        return None
    paid = [t for t in tests_of(s, project_id) if t.rung >= 6 and t.seen and t.did is not None and t.audience != "own"]
    test = max(paid, key=lambda t: t.id) if paid else None
    return {"units": units, "test": {"what": test.what, "did": test.did, "seen": test.seen, **people_to_reach(units, test.did, test.seen)} if test else None,
            # навіть якби купив кожен наш: межа, нижче якої не буває
            "at_least": people_to_reach(units, share["k"], share["n"])["from"] if share and share["k"] else None}
