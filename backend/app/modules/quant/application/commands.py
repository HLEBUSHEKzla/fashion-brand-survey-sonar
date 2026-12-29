"""Друга хвиля: анкета (Кано, MaxDiff, Van Westendorp, ODI, семантичний диференціал) і розрахунок (А8–А12)."""
import csv
import io
import json
import random
from datetime import datetime

import numpy as np
from pydantic import BaseModel, Field
from sqlalchemy import JSON, DateTime, Integer, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.modules.projects.api import get_context
from app.modules.analysis.api import insights
from app.modules.llm.api import ModelRole, get_gateway
from app.modules.methods.api import (
    MaxDiffTask,
    analyze_attribute,
    get_method,
    maxdiff_counts,
    mean_profile,
    opportunity_from_ratings,
    osgood_d,
    van_westendorp,
)
from app.modules.prioritization.api import apply_wave2, signal_rows
from app.modules.quant.domain.design import consistent_prices, design_versions
from app.modules.strategy.api import alternatives
from app.shared.db import Base, utcnow
from app.shared.events import publish
from app.shared.prompts import load_prompt

KANO_ANSWERS = ("like", "must_be", "neutral", "live_with", "dislike")
VW_COLUMNS = ("vw_too_cheap", "vw_cheap", "vw_expensive", "vw_too_expensive")


class Wave2Row(Base):
    __tablename__ = "wave2"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(Integer, unique=True, index=True)
    questionnaire: Mapped[dict] = mapped_column(JSON, default=dict)
    results: Mapped[dict] = mapped_column(JSON, default=dict)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class KanoFeature(BaseModel):
    id: str = Field(description="K1, K2...")
    feature: str
    functional: str = Field(description="«Як ви почуватиметеся, якщо ...?»")
    dysfunctional: str = Field(description="«Як ви почуватиметеся, якщо НЕ ...?»")
    source_key: str


class MaxDiffItem(BaseModel):
    id: str = Field(description="M1, M2...")
    text: str
    source_key: str


class PriceQuestion(BaseModel):
    id: str = Field(description="vw_too_cheap | vw_cheap | vw_expensive | vw_too_expensive")
    text: str


class Need(BaseModel):
    id: str = Field(description="N1, N2...")
    text: str = Field(description="потреба у форматі бажаного результату")
    source_key: str


class QuestionnaireOut(BaseModel):
    intro: str
    needs: list[Need]
    kano: list[KanoFeature]
    maxdiff_items: list[MaxDiffItem]
    price_product: str
    price_questions: list[PriceQuestion]


def build_questionnaire(s: Session, project_id: int, run_id: int | None = None) -> dict:
    sigs = [{"key": x.key, "claim": x.claim, "level": x.level_label} for x in signal_rows(s, project_id)]
    alts = [{"key": a["key"], "title": a["title"], "to_validate": a["to_validate"]} for a in alternatives(s, project_id)]
    methods = [{"id": m.method_id, "name": m.name, "purpose": m.purpose}
               for m in map(get_method, ("kano", "maxdiff_counts", "van_westendorp", "opportunity_odi"))]
    system, version = load_prompt("quant", "questionnaire", goods=get_context(s, project_id).goods)
    user = (f"<methods>\n{json.dumps(methods, ensure_ascii=False)}\n</methods>\n"
            f"<signals>\n{json.dumps(sigs, ensure_ascii=False, indent=1)}\n</signals>\n"
            f"<alternatives>\n{json.dumps(alts, ensure_ascii=False, indent=1)}\n</alternatives>\n"
            "Склади анкету другої хвилі за схемою: 3–6 потреб, 5–8 ознак Кано, 8–12 пунктів MaxDiff, 4 цінові питання.")
    res = get_gateway().run(task="quant.questionnaire", system=system, user=user, schema=QuestionnaireOut,
                            effort="low", max_tokens=12000, project_id=project_id, run_id=run_id)
    q = res.parsed.model_dump()
    axes = insights(s, project_id)["aesthetics"][:6]
    q["semantic"] = {"pairs": [{"left": x["left"], "right": x["right"]} for x in axes],
                     "objects": [{"key": al["key"], "title": al["title"]} for al in alternatives(s, project_id)], "target": {}}
    q["prompt_version"] = version
    q["criteria"] = ""
    q["created_at"] = utcnow().isoformat()
    row = _row(s, project_id)
    row.questionnaire, row.results = _derive(q), {}
    s.commit()
    return row.questionnaire


def _derive(q: dict) -> dict:
    """План показів і колонки файлу залежать від пунктів, тому після кожної правки рахуються заново."""
    versions = design_versions([m["id"] for m in q.get("maxdiff_items", [])])
    q["maxdiff_versions"] = versions
    q["maxdiff_tasks"] = versions[0] if versions else []
    n = len(q["maxdiff_tasks"])
    sem = q.get("semantic") or {"pairs": [], "objects": [], "target": {}}
    q["semantic"] = sem
    q["csv_columns"] = (
        ["respondent_id", "md_version"]
        + [f"imp_{x['id']}" for x in q.get("needs", [])] + [f"sat_{x['id']}" for x in q.get("needs", [])]
        + [f"kano_{k['id']}_{side}" for side in "fd" for k in q["kano"]]
        + [f"md_{i + 1}_{side}" for side in ("best", "worst") for i in range(n)]
        + list(VW_COLUMNS)
        + [f"sd_{o['key']}_{i}" for o in sem["objects"] for i in range(len(sem["pairs"]))])
    return q


def update_questionnaire(s: Session, project_id: int, new: dict) -> dict:
    """Ручні правки анкети. Старі результати після правки не відповідають анкеті, тому скидаються."""
    row = _row(s, project_id)
    if not row.questionnaire:
        raise ValueError("Спершу згенеруйте анкету другої хвилі")
    q = json.loads(json.dumps(row.questionnaire))
    for key in ("intro", "needs", "kano", "maxdiff_items", "price_product", "price_questions", "criteria"):
        if key in new:
            q[key] = new[key]
    for key in ("needs", "kano", "maxdiff_items"):
        ids = [x.get("id") for x in q.get(key, [])]
        if None in ids or "" in ids or len(set(ids)) != len(ids):
            raise ValueError(f"У розділі {key} кожен пункт повинен мати свій id")
    only_criteria = {k: v for k, v in q.items() if k != "criteria"} == {k: v for k, v in row.questionnaire.items() if k != "criteria"}
    if only_criteria and row.results:
        raise ValueError("Критерії рішення записують до того, як побачили результати")
    row.questionnaire = q if only_criteria else _derive(q)
    row.results = {}
    s.commit()
    return row.questionnaire


def set_target(s: Session, project_id: int, target: dict[str, float]) -> dict:
    row = _row(s, project_id)
    if not row.questionnaire:
        raise ValueError("Спершу згенеруйте анкету другої хвилі")
    q = json.loads(json.dumps(row.questionnaire))
    n = len(q["semantic"]["pairs"])
    if any(not k.isdigit() or int(k) >= n or not -3 <= float(v) <= 3 for k, v in target.items()):
        raise ValueError("Оцінка від −3 до 3 для кожної пари")
    q["semantic"]["target"] = {k: float(v) for k, v in target.items()}
    row.questionnaire = q
    s.commit()
    return q


class PilotIssue(BaseModel):
    persona: str
    item_id: str
    problem: str
    suggestion: str


class PilotOut(BaseModel):
    issues: list[PilotIssue]


def run_pilot(s: Session, project_id: int) -> dict:
    """Синтетичні персони шукають незрозумілі питання. Їхні відповіді даними не вважаються і не зберігаються."""
    row = _row(s, project_id)
    if not row.questionnaire:
        raise ValueError("Спершу згенеруйте анкету другої хвилі")
    q = json.loads(json.dumps(row.questionnaire))
    personas = [{"name": g["name"], "description": g["description"], "language": g["language"]} for g in insights(s, project_id)["segments"]]
    body = {k: q.get(k) for k in ("intro", "needs", "kano", "maxdiff_items", "price_product", "price_questions")}
    system, _ = load_prompt("quant", "pilot")
    res = get_gateway().run(task="quant.pilot", system=system, schema=PilotOut, role=ModelRole.SKEPTIC, effort="low", max_tokens=6000,
                            user=f"<personas>\n{json.dumps(personas, ensure_ascii=False)}\n</personas>\n<questionnaire>\n"
                                 f"{json.dumps(body, ensure_ascii=False, indent=1)}\n</questionnaire>\nЗнайди незрозумілі місця анкети.",
                            project_id=project_id)
    q["pilot"] = {"issues": [i.model_dump() for i in res.parsed.issues],
                  "note": "Це перевірка зрозумілості анкети синтетичними персонами. Вона не замінює пілот на 5–10 живих людях."}
    row.questionnaire = q
    s.commit()
    return q["pilot"]


def _row(s: Session, project_id: int) -> Wave2Row:
    row = s.scalar(select(Wave2Row).where(Wave2Row.project_id == project_id))
    if not row:
        row = Wave2Row(project_id=project_id)
        s.add(row)
        s.flush()
    return row


def _num(v) -> float | None:
    try:
        return float(str(v).replace(",", ".").replace(" ", "").replace("\u00a0", ""))
    except (TypeError, ValueError):
        return None


def import_results(s: Session, project_id: int, data: bytes, synthetic: bool = False) -> dict:
    row = _row(s, project_id)
    q = row.questionnaire
    if not q:
        raise ValueError("Спершу згенеруйте анкету другої хвилі")
    rows = list(csv.DictReader(io.StringIO(data.decode("utf-8-sig"))))
    if not rows:
        raise ValueError("Файл порожній")
    if not set(rows[0]) & (set(q["csv_columns"]) - {"respondent_id", "md_version"}):
        raise ValueError("У файлі немає жодної колонки цієї анкети. Перевірте заголовки")
    notes = []
    unique = {json.dumps({k: v for k, v in r.items() if k != "respondent_id"}, sort_keys=True, default=str): r for r in rows}
    if len(unique) < len(rows):
        notes.append(f"Повністю однакових анкет: {len(rows) - len(unique)}. Кожну враховано один раз.")
        rows = list(unique.values())

    kano = []
    for k in q["kano"]:
        pairs = [((r.get(f"kano_{k['id']}_f") or "").strip(), (r.get(f"kano_{k['id']}_d") or "").strip()) for r in rows]
        pairs = [p for p in pairs if p[0] in KANO_ANSWERS and p[1] in KANO_ANSWERS]
        try:
            res = analyze_attribute(pairs)
        except ValueError:
            continue
        kano.append({"id": k["id"], "feature": k["feature"], "n": res.n, "category": res.category, "tie": res.tie,
                     "significant": res.significant, "source_key": k.get("source_key", ""),
                     "counts": res.counts, "cs_plus": round(res.cs_plus, 3), "cs_minus": round(res.cs_minus, 3),
                     "cs_plus_ci": [round(x, 3) for x in res.cs_plus_ci], "cs_minus_ci": [round(x, 3) for x in res.cs_minus_ci],
                     "needs_review": res.needs_review})

    result = {"n": len(rows), "synthetic": synthetic, "kano": kano, "maxdiff": _maxdiff(q, rows),
              "opportunity": _opportunity(q, rows), "semantic": _semantic(q, rows)}
    result["van_westendorp"], excluded = _prices(rows)
    if excluded:
        notes.append(f"Цінових відповідей вилучено: {excluded}. Ціни мають зростати від «підозріло дешево» до «надто дорого».")
    if len(rows) < 30:
        notes.append(f"Лише {len(rows)} анкет: категорії Кано й місця MaxDiff можуть змінитися від кількох нових відповідей.")
    if not q.get("criteria"):
        notes.append("Критерії рішення не записано до збору даних, тому результат розвідувальний, а не підтверджувальний.")
    notes.append("Перевірено багато ознак одночасно: одна-дві «значущі» можуть бути випадковими. Названа ціна зазвичай вища за ту, яку справді платять.")
    result["quality"] = {"n_total": len(rows), "price_excluded": excluded, "notes": notes}
    row.results = result
    s.commit()
    if not synthetic:
        apply_wave2(s, project_id, _findings(q, result))
    publish(s, "WaveResultsImported", {"project_id": project_id, "n": len(rows), "synthetic": synthetic})
    return row.results


def _maxdiff(q: dict, rows: list[dict]) -> list[dict]:
    versions = q.get("maxdiff_versions") or [q["maxdiff_tasks"]]
    names = {m["id"]: m["text"] for m in q["maxdiff_items"]}
    people = []
    for r in rows:
        v = int(_num(r.get("md_version")) or 1)
        design = versions[v - 1] if 1 <= v <= len(versions) else []
        tasks = []
        for i, shown in enumerate(design, start=1):
            b, w = (r.get(f"md_{i}_best") or "").strip(), (r.get(f"md_{i}_worst") or "").strip()
            if b in shown and w in shown and b != w:
                tasks.append(MaxDiffTask(shown=shown, best=b, worst=w))
        if tasks:
            people.append(tasks)
    if not people:
        return []
    ids = list(names)
    net, seen = np.zeros((len(people), len(ids))), np.zeros((len(people), len(ids)))
    for p, tasks in enumerate(people):
        for t in tasks:
            net[p, ids.index(t.best)] += 1
            net[p, ids.index(t.worst)] -= 1
            for x in t.shown:
                seen[p, ids.index(x)] += 1
    # бутстреп по людях, а не по завданнях: відповіді однієї людини залежні
    pick = np.random.default_rng(42).integers(0, len(people), size=(1000, len(people)))
    boot = 100 * net[pick].sum(axis=1) / np.maximum(seen[pick].sum(axis=1), 1)
    low, high = np.quantile(boot, [0.025, 0.975], axis=0)
    return [{"id": m.item, "text": names.get(m.item, m.item), "score": round(m.score, 3), "score_100": round(m.score_100, 1),
             "ci": [round(float(low[ids.index(m.item)]), 1), round(float(high[ids.index(m.item)]), 1)],
             "best": m.best, "worst": m.worst, "shown": m.shown, "rank": m.rank}
            for m in maxdiff_counts([t for tasks in people for t in tasks])]


def _opportunity(q: dict, rows: list[dict]) -> list[dict]:
    out = []
    for nd in q.get("needs", []):
        pairs = [(_num(r.get(f"imp_{nd['id']}")), _num(r.get(f"sat_{nd['id']}"))) for r in rows]
        pairs = [(int(a), int(b)) for a, b in pairs if a in (1, 2, 3, 4, 5) and b in (1, 2, 3, 4, 5)]
        if len(pairs) < 5:
            continue
        o = opportunity_from_ratings([p[0] for p in pairs], [p[1] for p in pairs])
        out.append({"id": nd["id"], "text": nd["text"], "n": o.n, "importance": round(o.importance, 1),
                    "satisfaction": round(o.satisfaction, 1), "opportunity": round(o.opportunity, 1), "ci": [round(x, 1) for x in o.ci]})
    return sorted(out, key=lambda x: -x["opportunity"])


def _semantic(q: dict, rows: list[dict]) -> list[dict]:
    sem = q.get("semantic") or {}
    n = len(sem.get("pairs", []))
    out = []
    for o in sem.get("objects", []):
        ratings = [{str(i): _num(r.get(f"sd_{o['key']}_{i}")) for i in range(n)} for r in rows]
        ratings = [x for x in ratings if x and all(v is not None and -3 <= v <= 3 for v in x.values())]
        if not ratings:
            continue
        profile = mean_profile(ratings)
        target = sem.get("target") or {}
        out.append({"key": o["key"], "title": o["title"], "n": len(ratings), "profile": {k: round(v, 2) for k, v in profile.items()},
                    "distance": round(osgood_d(profile, target), 2) if set(target) == set(profile) else None})
    return sorted(out, key=lambda x: (x["distance"] is None, x["distance"] or 0))


def _prices(rows: list[dict]) -> tuple[dict | None, int]:
    answered = [[_num(r.get(c)) for c in VW_COLUMNS] for r in rows]
    answered = [p for p in answered if any(v is not None for v in p)]
    good = [p for p in answered if None not in p and consistent_prices(*p)]
    if len(good) < 5:
        return None, len(answered) - len(good)
    arr = np.array(good)
    v = van_westendorp(*arr.T)
    rng = np.random.default_rng(42)
    boot = [van_westendorp(*arr[rng.integers(0, len(arr), len(arr))].T) for _ in range(300)]

    def ci(name: str) -> list[float] | None:
        vals = [getattr(x, name) for x in boot if getattr(x, name) is not None]
        return [round(float(x)) for x in np.quantile(vals, [0.025, 0.975])] if len(vals) > 200 else None

    return {"n": len(good), "pmc": v.pmc, "opp": v.opp, "ipp": v.ipp, "pme": v.pme, "acceptable_range": v.acceptable_range,
            "ci": {k: ci(k) for k in ("pmc", "opp", "ipp", "pme")},
            "curves": {"prices": v.curves.prices, **v.curves.curves}}, len(answered) - len(good)


def _findings(q: dict, result: dict) -> dict[str, dict]:
    """Що друга хвиля каже про сигнал. Незначуща різниця між категоріями нічого не доводить."""
    names = {"M": "базова потреба", "O": "лінійна потреба", "A": "приваблива ознака", "I": "байдуже", "R": "хочуть протилежного", "Q": "питання не зрозуміли"}
    votes: dict[str, list[tuple[str, dict]]] = {}
    for k in result["kano"]:
        effect = "unclear"
        if k["n"] >= 30 and k["significant"]:
            effect = "supports" if k["category"] in "MOA" else "contradicts" if k["category"] in "IR" else "unclear"
        votes.setdefault(k["source_key"], []).append((effect, k))
    out = {}
    for key, items in votes.items():
        effects = {e for e, _ in items} - {"unclear"}
        out[key] = {"n": max(k["n"] for _, k in items), "effect": effects.pop() if len(effects) == 1 else "unclear",
                    "finding": "; ".join(f"{k['feature']} — {names[k['category']]}" for _, k in items if k["category"])}
    return out


def demo_results_csv(s: Session, project_id: int, n: int = 120, seed: int = 7) -> bytes:
    """Синтетичні відповіді для показу розрахунків. На рівні доказовості не впливають."""
    q = _row(s, project_id).questionnaire
    if not q:
        raise ValueError("Спершу згенеруйте анкету другої хвилі")
    rnd = random.Random(seed)
    weights = {k["id"]: rnd.random() for k in q["kano"]}
    md_pref = {m["id"]: rnd.random() for m in q["maxdiff_items"]}
    need = {x["id"]: (rnd.uniform(2.5, 4.8), rnd.uniform(1.5, 4)) for x in q.get("needs", [])}
    versions = q.get("maxdiff_versions") or [q["maxdiff_tasks"]]
    mood = {c: rnd.uniform(-2, 2) for c in q["csv_columns"] if c.startswith("sd_")}
    clip = lambda x, a, b: max(a, min(b, round(x)))  # noqa: E731
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=q["csv_columns"])
    w.writeheader()
    for i in range(n):
        v = i % len(versions)
        r = {"respondent_id": f"W{i + 1:03d}", "md_version": v + 1}
        for nid, (imp, sat) in need.items():
            r[f"imp_{nid}"], r[f"sat_{nid}"] = clip(rnd.gauss(imp, 1), 1, 5), clip(rnd.gauss(sat, 1), 1, 5)
        for k in q["kano"]:
            p = weights[k["id"]]
            r[f"kano_{k['id']}_f"] = rnd.choices(KANO_ANSWERS, [p + .3, .2, .3, .1, .05])[0]
            r[f"kano_{k['id']}_d"] = rnd.choices(KANO_ANSWERS, [.02, .1, .4, .3, p + .1])[0]
        for t, shown in enumerate(versions[v], start=1):
            ranked = sorted(shown, key=lambda x: md_pref[x] + rnd.gauss(0, .25), reverse=True)
            r[f"md_{t}_best"], r[f"md_{t}_worst"] = ranked[0], ranked[-1]
        base = max(150, rnd.gauss(520, 110))
        prices = [round(base * m) for m in (.35, .6, 1.15, 1.6)]
        r.update(zip(VW_COLUMNS, prices if rnd.random() > .05 else prices[::-1]))
        r.update({c: clip(rnd.gauss(m, 1), -3, 3) for c, m in mood.items()})
        w.writerow(r)
    return buf.getvalue().encode("utf-8")


def questionnaire_markdown(s: Session, project_id: int) -> str:
    """Текст анкети, який можна перенести в Google Forms або роздрукувати."""
    q = _row(s, project_id).questionnaire
    if not q:
        raise ValueError("Спершу згенеруйте анкету другої хвилі")
    kano = "Подобається / Так і має бути / Байдуже / Можу змиритися / Не подобається"
    out = ["# Анкета другої хвилі", "", q["intro"], "", "Назви в дужках — заголовки колонок у файлі з відповідями.", ""]
    if q.get("needs"):
        out += ["## Важливість і задоволеність", "", "Шкала 1–5: 1 — зовсім ні, 5 — дуже.", ""]
        for x in q["needs"]:
            out += [f"- {x['text']}", f"  - Наскільки це для вас важливо? (`imp_{x['id']}`)", f"  - Наскільки ви задоволені цим зараз? (`sat_{x['id']}`)"]
        out.append("")
    out += ["## Ставлення до ознак", "", f"Варіанти: {kano}. У файлі: like, must_be, neutral, live_with, dislike.", ""]
    for k in q["kano"]:
        out += [f"- {k['functional']} (`kano_{k['id']}_f`)", f"- {k['dysfunctional']} (`kano_{k['id']}_d`)"]
    names = {m["id"]: m["text"] for m in q["maxdiff_items"]}
    out += ["", "## Найважливіше і найменш важливе", "", "Кожна версія — для своєї третини людей; номер версії запишіть у колонку `md_version`.", ""]
    for v, tasks in enumerate(q.get("maxdiff_versions") or [q["maxdiff_tasks"]], start=1):
        out += [f"### Версія {v}", ""]
        for i, t in enumerate(tasks, start=1):
            out.append(f"{i}. {'; '.join(f'{names[x]} [{x}]' for x in t)} (`md_{i}_best`, `md_{i}_worst`)")
        out.append("")
    out += [f"## Ціна: {q['price_product']}", ""] + [f"- {p['text']} (`{p['id']}`)" for p in q["price_questions"]] + [""]
    sem = q.get("semantic") or {}
    if sem.get("pairs"):
        out += ["## Враження", "", "Оцініть кожен варіант від −3 (ліве слово) до 3 (праве).", ""]
        for o in sem["objects"]:
            out.append(f"### {o['title']}")
            out += [f"- {p['left']} — {p['right']} (`sd_{o['key']}_{i}`)" for i, p in enumerate(sem["pairs"])] + [""]
    return "\n".join(out)


def wave2(s: Session, project_id: int) -> dict:
    row = s.scalar(select(Wave2Row).where(Wave2Row.project_id == project_id))
    return {"questionnaire": row.questionnaire, "results": row.results} if row else {"questionnaire": {}, "results": {}}
