"""Дві сторони поруч: чого хочуть засновники і що кажуть люди.

Сонар нічого не зводить і не радить. Він показує, де сторони збіглися, де розійшлися і де одне заважає іншому.
Що з цього робити, команда вирішує на зустрічі своїми словами.
"""
from itertools import combinations
from statistics import median

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.modules.identity.api import members
from app.modules.methods.api import param, rank_gap_scores, rank_gap_words, side_of
from app.modules.prioritization.application.ours import circles_of
from app.modules.prioritization.infrastructure.models import ClashRow, SignalRow, VisionPointRow, WishRow

WISHES = {0: "не наше", 1: "байдуже", 2: "важливо", 3: "без цього бренд не наш"}
TOP = 10
SPLIT = 3     # стільки людей має бути з кожного боку, щоб казати, що потреба розділяє людей
SAME = 2      # стільки людей мають водночас хотіти одне й бути проти другого
FOUNDERS = ("founder", "owner")


def _needs(s: Session, project_id: int) -> list[SignalRow]:
    rows = [x for x in s.scalars(select(SignalRow).where(SignalRow.project_id == project_id)) if (x.review or {}).get("status") != "rejected"]
    return sorted(rows, key=lambda x: (-x.level * x.n_respondents, x.key))[:TOP]


def _own(s: Session, project_id: int) -> list[VisionPointRow]:
    return list(s.scalars(select(VisionPointRow).where(VisionPointRow.project_id == project_id).order_by(VisionPointRow.id)))


def _points(s: Session, project_id: int) -> list[str]:
    return [x.claim for x in _needs(s, project_id)] + [x.text for x in _own(s, project_id)]


def _wishes(s: Session, project_id: int) -> dict[int, dict[str, int]]:
    out: dict[int, dict[str, int]] = {}
    for w in s.scalars(select(WishRow).where(WishRow.project_id == project_id)):
        out.setdefault(w.user_id, {})[w.point] = w.wish
    return out


def _voices(x: SignalRow) -> tuple[set[str], set[str]]:
    return set((x.extra or {}).get("people") or [e["respondent"] for e in x.evidence]), {e["respondent"] for e in x.counter_evidence}


def _by_circle(who: set[str], circles: dict) -> dict[str, int]:
    return {n: sum(n in circles["of"].get(c, []) for c in who) for n in circles["names"]}


def clashes(s: Session, project_id: int, rows: list[SignalRow] | None = None) -> list[dict]:
    """Де одне заважає іншому. Перші три види видно з відповідей, четвертий позначила команда."""
    rows = _needs(s, project_id) if rows is None else rows
    circles = circles_of(s, project_id)
    voices = {x.claim: _voices(x) for x in rows}
    title = {x.claim: x.title for x in rows}
    empty = {"b": "", "b_title": "", "note": "", "id": None}
    out = []
    for x in rows:
        yes, no = voices[x.claim][0] - voices[x.claim][1], voices[x.claim][1]
        pro, con = _by_circle(yes, circles), _by_circle(no, circles)
        apart = [(a, b) for a in pro for b in con if a != b and pro[a] >= SAME and con[b] >= SAME and pro[a] > con[a] and con[b] > pro[b]]
        if apart:
            a, b = max(apart, key=lambda p: pro[p[0]] + con[p[1]])
            out.append({**empty, "kind": "circles", "a": x.claim, "a_title": x.title, "wants": a, "minds": b, "for": pro[a], "against": con[b]})
        elif min(len(yes), len(no)) >= SPLIT:
            out.append({**empty, "kind": "split", "a": x.claim, "a_title": x.title, "for": len(yes), "against": len(no)})
    for a in rows:
        for b in rows:
            both = voices[a.claim][0] & voices[b.claim][1] - voices[b.claim][0]
            if a is not b and len(both) >= SAME:
                out.append({**empty, "kind": "same_people", "a": a.claim, "b": b.claim, "a_title": a.title, "b_title": b.title, "people": len(both)})
    for c in s.scalars(select(ClashRow).where(ClashRow.project_id == project_id).order_by(ClashRow.id)):
        out.append({"kind": "team", "a": c.a, "b": c.b, "a_title": title.get(c.a, c.a), "b_title": title.get(c.b, c.b), "note": c.note, "id": c.id})
    return out


def _order(names: dict[int, str], wishes: dict[int, dict[str, int]], titles: dict[str, str]) -> dict | None:
    """Двоє засновників, які розставили важливе найбільш по-різному. Хто з них має рацію, Сонар не каже."""
    if len(titles) < param("rank_gap", "min_items"):
        return None
    pairs = [(rank_gap_scores({p: wishes[a][p] for p in titles}, {p: wishes[b][p] for p in titles}), a, b) for a, b in combinations(names, 2)]
    if not pairs:
        return None
    r, a, b = max(pairs, key=lambda x: x[0]["gap"])
    return {"a": names[a], "b": names[b], "words": (words := rank_gap_words(r["gap"])), "same": words == rank_gap_words(0), "about": [titles[p] for p in r["top"]]}


def sides(s: Session, project_id: int, user_id: int | None = None) -> dict:
    """Чужі оцінки закриті, доки людина не поставила свої: інакше друга відповідь повторює першу."""
    rows, own, wishes, circles = _needs(s, project_id), _own(s, project_id), _wishes(s, project_id), circles_of(s, project_id)
    points = [x.claim for x in rows] + [x.text for x in own]
    voting = [m for m in members(s, project_id) if m["role"] in FOUNDERS or m["user_id"] in wishes]
    done = {m["user_id"] for m in voting if points and all(p in wishes.get(m["user_id"], {}) for p in points)}
    opened = user_id is None or user_id in done
    my = wishes.get(user_id, {}) if user_id is not None else {}

    def wished(point: str) -> dict:
        got = {m["name"]: wishes[m["user_id"]][point] for m in voting if m["user_id"] in done and point in wishes.get(m["user_id"], {})} if opened else {}
        values = list(got.values())
        return {"my": my.get(point), "wishes": got, "wanted": median(values) >= 2 if values else None, "apart": bool(values) and max(values) - min(values) >= 2}

    items = []
    for x in rows:
        yes, no = _voices(x)
        w = wished(x.claim)
        items.append({"point": x.claim, "title": x.title, "own": False, "id": x.id, "level": x.level, "people": len(yes), "against": len(no), "circles": _by_circle(yes, circles), "circles_against": _by_circle(no, circles), **w,
                      "side": side_of(w["wanted"], x.level >= 2) if w["wanted"] is not None else None})
    for x in own:
        w = wished(x.text)
        items.append({"point": x.text, "title": x.text, "own": True, "id": x.id, "level": 0, "people": 0, "against": 0, "circles": {}, "circles_against": {}, **w,
                      "side": side_of(w["wanted"], False) if w["wanted"] is not None else None})
    return {"items": items, "wishes": WISHES, "opened": opened, "ready": len(done), "voting": len(voting), "left": sum(p not in my for p in points),
            "order": _order({m["user_id"]: m["name"] for m in voting if m["user_id"] in done}, wishes, {i["point"]: i["title"] for i in items}) if opened else None,
            "clashes": clashes(s, project_id, rows), "names": circles["names"]}


def set_wish(s: Session, project_id: int, user_id: int, point: str, wish: int) -> None:
    if wish not in WISHES:
        raise ValueError("Оцінка: " + ", ".join(WISHES.values()))
    if point not in _points(s, project_id):
        raise KeyError(point)
    s.execute(delete(WishRow).where(WishRow.project_id == project_id, WishRow.user_id == user_id, WishRow.point == point))
    s.add(WishRow(project_id=project_id, user_id=user_id, point=point, wish=wish))
    s.commit()


def add_vision(s: Session, project_id: int, text: str, by: str) -> None:
    text = text.strip()
    if not text:
        raise ValueError("Напишіть, чого хочете ви самі")
    if text in _points(s, project_id):
        raise ValueError("Такий пункт уже є")
    s.add(VisionPointRow(project_id=project_id, text=text[:400], by=by))
    s.commit()


def drop_vision(s: Session, project_id: int, point_id: int) -> None:
    row = s.get(VisionPointRow, point_id)
    if row is None or row.project_id != project_id:
        raise KeyError(point_id)
    s.execute(delete(WishRow).where(WishRow.project_id == project_id, WishRow.point == row.text))
    s.execute(delete(ClashRow).where(ClashRow.project_id == project_id, (ClashRow.a == row.text) | (ClashRow.b == row.text)))
    s.delete(row)
    s.commit()


def add_clash(s: Session, project_id: int, a: str, b: str, note: str, by: str) -> None:
    known = _points(s, project_id)
    if a not in known or b not in known:
        raise KeyError(a)
    if a == b:
        raise ValueError("Виберіть два різні пункти")
    if not note.strip():
        raise ValueError("Напишіть, чим саме одне заважає іншому")
    s.execute(delete(ClashRow).where(ClashRow.project_id == project_id, ((ClashRow.a == a) & (ClashRow.b == b)) | ((ClashRow.a == b) & (ClashRow.b == a))))
    s.add(ClashRow(project_id=project_id, a=a, b=b, note=note.strip(), by=by))
    s.commit()


def drop_clash(s: Session, project_id: int, clash_id: int) -> None:
    row = s.get(ClashRow, clash_id)
    if row is None or row.project_id != project_id:
        raise KeyError(clash_id)
    s.delete(row)
    s.commit()


def side_facts(s: Session, project_id: int) -> dict:
    """Що підказати на кроці. Доки оцінили не всі, про чужі бажання мовчимо: інакше вказівка підкаже відповідь."""
    d = sides(s, project_id)
    if not d["voting"] or d["ready"] < d["voting"]:
        return {"wishes_ready": 0} | dict.fromkeys(("clash_pairs", "clash_a", "clash_b", "split_needs", "split_title", "split_for", "split_against", "vision_silent",
                                                    "vision_silent_name", "wanted_all", "wishes_apart", "wishes_apart_name"))
    wanted = {i["point"] for i in d["items"] if i["wanted"]}
    hurt = [c for c in d["clashes"] if (c["a"] in wanted and c["b"] in wanted if c["b"] else c["a"] in wanted)]
    pair = next((c for c in hurt if c["b"]), None)
    split = next((c for c in hurt if not c["b"]), None)
    silent = [i["title"] for i in d["items"] if i["side"] == "founders"]
    apart = [i["title"] for i in d["items"] if i["apart"]]
    return {"wishes_ready": d["ready"], "clash_pairs": sum(bool(c["b"]) for c in hurt), "clash_a": pair["a_title"] if pair else None, "clash_b": pair["b_title"] if pair else None,
            "split_needs": sum(not c["b"] for c in hurt), "split_title": split["a_title"] if split else None,
            "split_for": split["for"] if split else None, "split_against": split["against"] if split else None,
            "vision_silent": len(silent), "vision_silent_name": silent[0] if silent else None,
            "wanted_all": len(d["items"]) >= 4 and len(wanted) == len(d["items"]), "wishes_apart": len(apart), "wishes_apart_name": apart[0] if apart else None}
