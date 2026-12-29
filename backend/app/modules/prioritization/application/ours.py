"""Хто з опитаних «наші»: одне або кілька кіл людей, їхній розмір, спільне й різне.

Аудиторія не буває лише широкою чи вузькою. Той самий бренд може бути своїм і для готичних дівчат, і для модних міських:
це два кола різного розміру, вони перетинаються і подекуди хочуть різного. Кола описує команда, Сонар показує, що видно у відповідях.

Головна небезпека — коло в міркуванні: відібрати тих, кому подобається ідея, і зробити висновок, що ідея подобається. Тому за
ставленням до ідеї людей відбирати не можна, результат показано за кількома способами відбору, а кола, описані після відповідей,
лишаються здогадом, доки їх не підтвердять нові люди. Рівень доказовості від вибору не змінюється.

На старті своїх людей часто ще не знають, і це нормально. Тому «ще не знаємо» — повноцінна відповідь, коло можна записати самою
назвою, а з відповідей видно, за що зачепитися і кого ще не чули. Зачіпка не стає висновком: її перевіряють нові люди.
"""
import re
from itertools import combinations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.ingestion.api import respondents
from app.modules.methods.api import CORE, NEAR, OTHER, UNKNOWN, benjamini_hochberg, criteria, fisher_exact, membership, param, people_to_reach, two_group_size
from app.modules.prioritization.application.behavior import tests_of
from app.modules.prioritization.application.closed import FDR, _binary, _forms
from app.modules.prioritization.application.links import _no_mirrors, _themes, links
from app.modules.prioritization.application.words import _find, _positive, _share
from app.modules.prioritization.infrastructure.models import AudienceChoiceRow
from app.modules.survey_plan.api import get_plan, is_reaction, is_style, question_index
from app.shared.events import collect
from app.shared.revision import until_written

UNDERAGE = re.compile(r"до 1[68]|молодш", re.I)  # їхніх відповідей не беремо, тож і шукати їх не радимо
MAX_CIRCLES, MAX_SIGNS = 4, 4  # що більше ознак, то легше підібрати їх під бажану відповідь і то менше людей лишається


def rows_of(s: Session, project_id: int) -> list[AudienceChoiceRow]:
    return list(s.scalars(select(AudienceChoiceRow).where(AudienceChoiceRow.project_id == project_id).order_by(AudienceChoiceRow.id)))


def _signed(row: AudienceChoiceRow) -> list[dict]:
    """Кола, які вже можна впізнати у відповідях."""
    return [c for c in row.circles if c["signs"]]


def _clues(s: Session, project_id: int, allowed: list[dict], questions: dict[str, dict]) -> list[dict]:
    """За що зачепитися, коли своїх ще не знають: люди з якою звичкою відповідають інакше. Ставлення до ідеї не показуємо, щоб не відбирали за ним."""
    ok = {(c["q"], o) for c in allowed for o in c["options"]}
    found, out = links(s, project_id), {}
    for firm, rows in ((True, found["links"]), (False, found["weak"])):
        for f in rows:
            a, b = f["a"], f["b"]
            if any(not x["said"] and is_reaction(questions[x["q"]]) for x in (a, b)):
                continue
            if (a["q"], a["option"]) not in ok:
                a, b = b, a
            if (a["q"], a["option"]) not in ok:
                continue
            if "size" in (questions[a["q"]].get("method"), questions.get(b["q"], {}).get("method")):
                continue  # розмір тіла не описує, хто людина
            c = out.setdefault((a["q"], a["option"]), {"q": a["q"], "option": a["option"], "text": a["text"], "firm": firm, "with": []})
            c["with"].append({"option": b["option"], "text": b["text"], "said": b["said"], "direction": f["direction"]})
    return [{**c, "with": c["with"][:3]} for c in out.values()][:4]


def _unheard(questions: dict[str, dict], allowed: list[dict], answers: list[dict]) -> list[dict]:
    """Кого ще майже не чули: відповіді, які дала щонайбільше одна людина. Стиль першим."""
    ok, out = {c["q"] for c in allowed}, {}
    for q, label, v in _binary(questions, answers):
        if q in ok and questions[q].get("method") not in ("size", "bought") and not UNDERAGE.search(label) and sum(x is True for x in v) <= 1:
            out.setdefault(q, {"text": questions[q]["text"], "options": [], "style": is_style(questions[q])})["options"].append(label)
    return sorted(out.values(), key=lambda x: not x["style"])[:3] if answers else []


def _choices(questions: dict[str, dict]) -> list[dict]:
    """За чим можна впізнати своїх: ситуація, звички, стиль, вік. Ставлення до ідеї сюди не входить."""
    out: dict[str, dict] = {}
    for qid, label, _ in _binary(questions, []):
        if not is_reaction(questions[qid]):
            out.setdefault(qid, {"q": qid, "text": questions[qid]["text"], "options": []})["options"].append(label)
    return list(out.values())


def _signs(signs: list[dict], questions: dict[str, dict], allowed: dict[str, list[str]]) -> list[dict]:
    clean = []
    for x in signs:
        if x["q"] in questions and x["q"] not in allowed:
            raise ValueError("За ставленням до вашої ідеї чи до вас людей відбирати не можна: тоді вийде, що ідея подобається всім вашим. Оберіть ситуацію, звичку або стиль")
        options = [o for o in allowed.get(x["q"], []) if o in x["options"]]
        if not options:
            raise ValueError("Виберіть відповідь, за якою впізнаєте цих людей")
        if x["q"] in {c["q"] for c in clean}:
            raise ValueError("Одне запитання може бути лише однією ознакою")
        clean.append({"q": x["q"], "options": options, "must": bool(x.get("must"))})
    if len(clean) > MAX_SIGNS:
        raise ValueError(f"Досить {MAX_SIGNS} ознак. Що їх більше, то легше підібрати потрібну відповідь")
    return clean


def choose(s: Session, project_id: int, circles: list[dict], reason: str, by: str) -> None:
    """Порожній перелік означає «ще не знаємо». Коло без ознак — здогад, записаний словами."""
    questions = question_index(get_plan(s, project_id))
    allowed = {c["q"]: c["options"] for c in _choices(questions)}
    names = [c["name"].strip()[:60] for c in circles]
    if not all(names) or len(set(names)) < len(names):
        raise ValueError("Назвіть кожне коло людей по-своєму")
    if len(circles) > MAX_CIRCLES:
        raise ValueError(f"Досить {MAX_CIRCLES} кіл. На більше не вистачить ні відповідей, ні речей")
    clean = [{"name": n, "signs": _signs(c["signs"], questions, allowed)} for n, c in zip(names, circles)]
    rows = rows_of(s, project_id)
    if rows and rows[-1].circles == clean:
        rows[-1].reason = reason.strip()
    else:
        known = [r["code"] for r in respondents(s, project_id) if r["source_type"] == "form"]
        s.add(AudienceChoiceRow(project_id=project_id, circles=clean, reason=reason.strip(), known=known, by=by))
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
    return [membership(m, [x["must"] for x in signs])[0] for m in _marks(signs, questions, answers)]


def _inside(split: list[str]) -> list[bool | None]:
    return [None if g == UNKNOWN else g in (CORE, NEAR) for g in split]


def _any(marks: list[list[bool | None]]) -> list[bool | None]:
    """Чи людина хоч в одному колі. «Не знаємо» — лише тоді, коли в жодному певно немає, а про якесь невідомо."""
    return [True if True in m else None if None in m else False for m in zip(*marks)]


@until_written
def circles_of(s: Session, project_id: int) -> dict:
    """Назви кіл і хто в якому: `{names, of: {код: [назви]}, outside: [коди]}`. Людина може бути в кількох колах."""
    rows = rows_of(s, project_id)
    circles = _signed(rows[-1]) if rows else []
    if not circles:
        return {"names": [], "of": {}, "outside": []}
    forms, _, questions = _forms(s, project_id, with_codes=True)
    answers = [r["answers"] for r in forms]
    inside = {c["name"]: _inside(_split(c["signs"], questions, answers)) for c in circles}
    some = _any(list(inside.values()))
    return {"names": list(inside), "of": {f["code"]: [n for n, v in inside.items() if v[i]] for i, f in enumerate(forms) if some[i]},
            "outside": [f["code"] for i, f in enumerate(forms) if some[i] is False]}


def our_codes(s: Session, project_id: int) -> set[str]:
    return set(circles_of(s, project_id)["of"])


@until_written
def ours(s: Session, project_id: int) -> dict:
    history = rows_of(s, project_id)
    row = history[-1] if history else None
    forms, _, questions = _forms(s, project_id, with_codes=True)
    few = param("audience_fit", "min_people")
    out = {"circles": [], "chosen": row.circles if row else [], "reason": row.reason if row else "", "choices": _choices(questions), "max_signs": MAX_SIGNS, "max_circles": MAX_CIRCLES,
           "forms": len(forms), "ready": False, "chosen_before": bool(row and not row.known), "changes": sum(bool(h.known and _signed(h)) for h in history), "min_people": few,
           # none — ще не питали, unknown — команда чесно не знає, guess — є здогад
           "state": "none" if row is None else "guess" if row.circles else "unknown", "in_words": [c["name"] for c in row.circles if not c["signs"]] if row else []}
    circles, codes, answers = _signed(row) if row else [], [r["code"] for r in forms], [r["answers"] for r in forms]
    out |= {"clues": _clues(s, project_id, out["choices"], questions), "unheard": _unheard(questions, out["choices"], answers)}
    if not circles or not forms:
        return out
    kinds = {r["code"]: r["audience"] for r in respondents(s, project_id)}
    split = {c["name"]: _split(c["signs"], questions, answers) for c in circles}
    inside = {n: _inside(v) for n, v in split.items()}
    mine = _any(list(inside.values()))
    outside = [m is False for m in mine]
    items = _answers(s, project_id, questions, codes, answers)
    fresh = [c not in set(row.known or []) for c in codes]
    found = _different(circles, inside, outside, items)

    def size(v: list[bool | None]) -> dict | None:
        """Частку рахуємо лише серед незнайомих: свої прийшли не випадково."""
        seen = [m for c, m in zip(codes, v) if m is not None and kinds.get(c) == "strangers"]
        return _share(sum(seen), len(seen)) if len(seen) >= few else None

    for c in circles:
        n, v = c["name"], inside[c["name"]]
        k, late = sum(m is True for m in v), sum(m is True and f for m, f in zip(v, fresh))
        out["circles"].append({"name": n, "people": k, "exact": split[n].count(CORE), "near": split[n].count(NEAR), "unknown": split[n].count(UNKNOWN), "few": k < few,
                               "known_us": sum(m is True and kinds.get(x) == "own" for x, m in zip(codes, v)), "share": size(v),
                               "found": [f for f in found["found"] if f["circle"] == n][:6], "weak": [f for f in found["weak"] if f["circle"] == n][:3],
                               "idea": _idea(c["signs"], questions, answers, split[n], v, outside), "new": {"people": late, "needed": few, "enough": late >= few},
                               "who": sorted(x for x, m in zip(codes, v) if m)})
    total = sum(m is True for m in mine)
    out.update(ready=True, tested=found["tested"], people=total, outside=sum(outside), unknown=sum(m is None for m in mine), share=size(mine),
               several=sum(sum(v[i] is True for v in inside.values()) > 1 for i in range(len(codes))), pairs=_pairs(inside, items, circles),
               reach=_reach(s, project_id, size(mine)), new_people=sum(fresh))
    return out


def _answers(s: Session, project_id: int, questions: dict, codes: list[str], answers: list[dict]) -> list[dict]:
    items = [{"q": q, "option": label, "text": questions[q]["text"], "said": False, "v": v} for q, label, v in _binary(questions, answers)
             if questions[q].get("method") not in ("repeat", "attention_check")]
    return _no_mirrors(items) + [{"q": k, "option": t, "text": "тема розповідей", "said": True, "v": [c in who for c in codes]} for k, t, who in _themes(s, project_id)]


def _gap(i: dict, left: list[bool | None], right: list[bool | None]) -> dict | None:
    """Скільки людей ліворуч і праворуч відповіли так. Одиничні й майже спільні для всіх відповіді порівнювати нема чого."""
    a = [x for x, m in zip(i["v"], left) if m is True and x is not None]
    b = [x for x, m in zip(i["v"], right) if m is True and x is not None]
    if min(len(a), len(b)) < param("answer_links", "min_group") or not 3 <= sum(a) + sum(b) <= len(a) + len(b) - 3:
        return None
    return {k: i[k] for k in ("q", "option", "text", "said")} | {"k": sum(a), "n": len(a), "rest_k": sum(b), "rest_n": len(b), "gap": sum(a) / len(a) - sum(b) / len(b),
                                                                 "p": fisher_exact(sum(a), len(a), sum(b), len(b))}


def _sorted(found: list[dict]) -> dict:
    for f, q in zip(found, benjamini_hochberg([f["p"] for f in found])):
        f["q_value"] = q
    by = lambda fs: sorted(fs, key=lambda f: f["p"])  # noqa: E731
    return {"tested": len(found), "found": by(f for f in found if f["q_value"] <= FDR), "weak": by(f for f in found if f["q_value"] > FDR and f["p"] <= 0.05)}


def _different(circles: list[dict], inside: dict, outside: list[bool], items: list[dict]) -> dict:
    """Чи справді люди в колі інші, ніж ті, хто поза всіма колами. Самі ознаки не порівнюємо: за ними й відбирали."""
    out = []
    for c in circles:
        chosen = {x["q"] for x in c["signs"]}
        out += [{"circle": c["name"], **g} for i in items if i["q"] not in chosen and (g := _gap(i, inside[c["name"]], outside))]
    return _sorted(out)


def _pairs(inside: dict, items: list[dict], circles: list[dict]) -> list[dict]:
    """Кола між собою: хто в обох і в чому вони різні. Порівнюємо лише тих, хто належить до одного з двох."""
    signs = {c["name"]: {x["q"] for x in c["signs"]} for c in circles}
    out = []
    for a, b in combinations(inside, 2):
        va, vb = inside[a], inside[b]
        only_a, only_b = [x is True and y is not True for x, y in zip(va, vb)], [y is True and x is not True for x, y in zip(va, vb)]
        got = _sorted([g for i in items if i["q"] not in signs[a] | signs[b] and (g := _gap(i, only_a, only_b))])
        out.append({"a": a, "b": b, "both": sum(x is True and y is True for x, y in zip(va, vb)), "only_a": sum(only_a), "only_b": sum(only_b),
                    "tested": got["tested"], "found": got["found"][:5], "weak": got["weak"][:3]})
    return out


def _idea(signs: list[dict], questions: dict, answers: list[dict], split: list[str], inside: list[bool | None], outside: list[bool]) -> dict | None:
    """Чи хочуть ідею в цьому колі більше, ніж поза колами, і чи тримається це, коли ознаки трохи змінити."""
    qid = _find(questions, "intent")
    if not qid:
        return None
    yes = _positive(questions[qid])
    said = [criteria.picks(a[qid], yes) if str(a.get(qid, "")).strip() else None for a in answers]
    pick = lambda want: [x for x, w in zip(said, want) if w is True and x is not None]  # noqa: E731
    a, b, low = pick(inside), pick(outside), param("answer_links", "min_group")
    if not a:
        return None
    ways = [("як описали", inside), ("лише ті, в кого збіглося все", [g == CORE for g in split])]
    if len(signs) > 1:
        ways += [(f"без ознаки «{questions[x['q']]['text'].rstrip('?. ')}»", _inside(_split([y for y in signs if y is not x], questions, answers))) for x in signs]
    counted = [{"way": name, **_share(sum(v), len(v))} for name, want in ways if len(v := pick(want)) >= low]
    enough = min(len(a), len(b)) >= low
    p, gap = (fisher_exact(sum(a), len(a), sum(b), len(b)), sum(a) / len(a) - sum(b) / len(b)) if enough else (None, None)
    return {"question": questions[qid]["text"], "ours": _share(sum(a), len(a)), "rest": _share(sum(b), len(b)) if b else None, "p": p,
            # «більше» лише тоді, коли різниця не схожа на звичайний випадковий розкид
            "state": "few" if not enough else "more" if gap > 0 and p <= 0.05 else "less" if gap < 0 and p <= 0.05 else "same",
            "ways": counted, "from": min((w["share"] for w in counted), default=None), "to": max((w["share"] for w in counted), default=None)}


@until_written
def own_and_strangers(s: Session, project_id: int) -> dict:
    """Свої прихильніші за ринок. Де вони відповідають інакше, там покладатися треба на незнайомих."""
    forms, _, questions = _forms(s, project_id, with_codes=True)
    kinds = {r["code"]: r["audience"] for r in respondents(s, project_id)}
    codes, answers = [r["code"] for r in forms], [r["answers"] for r in forms]
    own, strange = [kinds.get(c) == "own" for c in codes], [kinds.get(c) == "strangers" for c in codes]
    items = [i for i in _answers(s, project_id, questions, codes, answers) if questions.get(i["q"], {}).get("method") != "knows_brand"]
    got = _sorted([g for i in items if (g := _gap(i, own, strange))])
    big = max((g["gap"] for g in got["found"]), key=abs, default=None)
    return {"own": sum(own), "strangers": sum(strange), "unknown": len(codes) - sum(own) - sum(strange), "tested": got["tested"], "found": got["found"][:6], "weak": got["weak"][:3],
            "min_group": param("answer_links", "min_group"), "biggest_gap": big,
            # скільки людей у кожній групі треба, щоб помітити різницю 30% проти 65% і меншу, 30% проти 50%
            "needed": {"big": two_group_size(0.30, 0.65), "small": two_group_size(0.30, 0.50)}}


@until_written
def then_and_now(s: Session, project_id: int) -> dict:
    """Чи змінилися люди. Два опитування розділяє найдовша перерва між відповідями; коротка перерва нічого не розділяє."""
    forms, _, questions = _forms(s, project_id, with_codes=True)
    came = {r["code"]: r["came"] for r in respondents(s, project_id) if r["came"]}
    days, pause = sorted({came[f["code"]] for f in forms if f["code"] in came}), param("over_time", "min_pause_days")
    out = {"then": None, "now": None, "tested": 0, "found": [], "weak": [], "min_group": param("answer_links", "min_group"), "min_pause_days": pause, "last": days[-1].date().isoformat() if days else None}
    breaks = [(b - a, a, b) for a, b in zip(days, days[1:])]
    longest = max(breaks, key=lambda x: x[0], default=None)
    if longest is None or longest[0].days < pause:
        return out
    codes, answers, since = [f["code"] for f in forms], [f["answers"] for f in forms], longest[2]
    now, then = [c in came and came[c] >= since for c in codes], [c in came and came[c] < since for c in codes]
    got = _sorted([g for i in _answers(s, project_id, questions, codes, answers) if (g := _gap(i, now, then))])
    return out | {"then": {"until": longest[1].date().isoformat(), "people": sum(then)}, "now": {"since": since.date().isoformat(), "people": sum(now)},
                  "tested": got["tested"], "found": got["found"][:6], "weak": got["weak"][:3]}


def _reach(s: Session, project_id: int, share: dict | None) -> dict | None:
    """Скільки людей треба, щоб продати стільки, скільки просить бізнес-план. Без оплаченого вчинку частку покупців не вигадуємо."""
    units = next((x["units"] for x in collect(s, "SalesNeeded", {"project_id": project_id}) if x.get("units")), None)
    if not units:
        return None
    paid = [t for t in tests_of(s, project_id) if t.rung >= 6 and t.seen and t.did is not None and t.audience != "own"]
    test = max(paid, key=lambda t: t.id) if paid else None
    return {"units": units, "test": {"what": test.what, "did": test.did, "seen": test.seen, **people_to_reach(units, test.did, test.seen)} if test else None,
            # навіть якби купив кожен «наш»: межа, нижче якої не буває
            "at_least": people_to_reach(units, share["k"], share["n"])["from"] if share and share["k"] else None}


def our_facts(s: Session, project_id: int) -> dict:
    d = ours(s, project_id)
    circles = [c for c in d["circles"] if not c["few"]]
    unproven = [c for c in d["circles"] if not c["new"]["enough"]] if d["ready"] and not d["chosen_before"] else []
    alike = [c["name"] for c in circles if d["tested"] and not c["found"] and not c["weak"]]
    cold = [c["name"] for c in circles if c["idea"] and c["idea"]["state"] in ("same", "less")]
    apart = next(((p, f) for p in d.get("pairs", []) for f in p["found"]), None)
    return {"forms_count": d["forms"], "audience_state": d["state"], "circles": len(d["chosen"]), "circles_seen": len(d["circles"]), "clues": len(d["clues"]), "clue": d["clues"][0]["option"] if d["clues"] else None, "circles_unproven": len(unproven), "circle_changes": d["changes"],
            "circle_unproven_name": unproven[0]["name"] if unproven else None, "circle_needed": unproven[0]["new"]["needed"] - unproven[0]["new"]["people"] if unproven else None,
            "circles_alike": len(alike), "circle_alike": alike[0] if alike else None, "circles_cold": len(cold), "circle_cold": cold[0] if cold else None,
            "circles_apart": sum(bool(p["found"]) for p in d.get("pairs", [])), "circle_a": apart[0]["a"] if apart else None, "circle_b": apart[0]["b"] if apart else None,
            "circle_about": (apart[1]["option"] if apart[1]["said"] else apart[1]["text"].rstrip("?. ")) if apart else None}
