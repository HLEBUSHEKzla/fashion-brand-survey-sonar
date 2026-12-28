"""Друга хвиля: анкета (Кано, MaxDiff, Van Westendorp) і розрахунок результатів (А8, А10, А11)."""
import csv
import io
import json
import random
from datetime import datetime

from pydantic import BaseModel, Field
from sqlalchemy import JSON, DateTime, Integer, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.modules.llm.api import get_gateway
from app.modules.methods.api import MaxDiffTask, analyze_attribute, get_method, maxdiff_counts, van_westendorp
from app.modules.prioritization.api import signal_rows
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


class QuestionnaireOut(BaseModel):
    intro: str
    kano: list[KanoFeature]
    maxdiff_items: list[MaxDiffItem]
    price_product: str
    price_questions: list[PriceQuestion]


def _design_tasks(items: list[str], per_task: int = 4, seed: int = 1) -> list[list[str]]:
    """Простий збалансований дизайн: кожен пункт показується приблизно однаково часто."""
    rnd = random.Random(seed)
    n_tasks = max(6, round(len(items) * 3 / per_task))
    pool, tasks = [], []
    for _ in range(n_tasks):
        if len(pool) < per_task:
            extra = items[:]
            rnd.shuffle(extra)
            pool += extra
        task = []
        while len(task) < per_task and pool:
            it = pool.pop(0)
            if it not in task:
                task.append(it)
        tasks.append(task)
    return tasks


def build_questionnaire(s: Session, project_id: int, run_id: int | None = None) -> dict:
    sigs = [{"key": x.key, "claim": x.claim, "level": x.level_label} for x in signal_rows(s, project_id)]
    alts = [{"key": a["key"], "title": a["title"], "to_validate": a["to_validate"]} for a in alternatives(s, project_id)]
    methods = [{"id": m.method_id, "name": m.name, "purpose": m.purpose}
               for m in (get_method("kano"), get_method("maxdiff_counts"), get_method("van_westendorp"))]
    system, version = load_prompt("quant", "questionnaire")
    user = (f"<methods>\n{json.dumps(methods, ensure_ascii=False)}\n</methods>\n"
            f"<signals>\n{json.dumps(sigs, ensure_ascii=False, indent=1)}\n</signals>\n"
            f"<alternatives>\n{json.dumps(alts, ensure_ascii=False, indent=1)}\n</alternatives>\n"
            "Склади анкету другої хвилі за схемою: 5–8 ознак Кано, 8–12 пунктів MaxDiff, 4 цінові питання.")
    res = get_gateway().run(task="quant.questionnaire", system=system, user=user, schema=QuestionnaireOut,
                            effort="low", max_tokens=12000, project_id=project_id, run_id=run_id)
    q = res.parsed.model_dump()
    q["maxdiff_tasks"] = _design_tasks([m["id"] for m in q["maxdiff_items"]])
    q["prompt_version"] = version
    q["csv_columns"] = (["respondent_id"] + [f"kano_{k['id']}_f" for k in q["kano"]] + [f"kano_{k['id']}_d" for k in q["kano"]]
                        + [f"md_{i + 1}_best" for i in range(len(q["maxdiff_tasks"]))]
                        + [f"md_{i + 1}_worst" for i in range(len(q["maxdiff_tasks"]))] + list(VW_COLUMNS))
    row = _row(s, project_id)
    row.questionnaire, row.results = q, {}
    s.commit()
    return q


def _row(s: Session, project_id: int) -> Wave2Row:
    row = s.scalar(select(Wave2Row).where(Wave2Row.project_id == project_id))
    if not row:
        row = Wave2Row(project_id=project_id)
        s.add(row)
        s.flush()
    return row


def import_results(s: Session, project_id: int, data: bytes) -> dict:
    row = _row(s, project_id)
    q = row.questionnaire
    if not q:
        raise ValueError("Спершу згенеруйте анкету другої хвилі")
    rows = list(csv.DictReader(io.StringIO(data.decode("utf-8-sig"))))
    if not rows:
        raise ValueError("Файл порожній")

    kano = []
    for k in q["kano"]:
        pairs = [(r.get(f"kano_{k['id']}_f", "").strip(), r.get(f"kano_{k['id']}_d", "").strip()) for r in rows]
        pairs = [p for p in pairs if p[0] in KANO_ANSWERS and p[1] in KANO_ANSWERS]
        if not pairs:
            continue
        res = analyze_attribute(pairs)
        kano.append({"id": k["id"], "feature": k["feature"], "n": res.n, "category": res.category, "tie": res.tie,
                     "counts": res.counts, "cs_plus": round(res.cs_plus, 3), "cs_minus": round(res.cs_minus, 3),
                     "cs_plus_ci": [round(x, 3) for x in res.cs_plus_ci], "cs_minus_ci": [round(x, 3) for x in res.cs_minus_ci],
                     "needs_review": res.needs_review})

    tasks = []
    for r in rows:
        for i, shown in enumerate(q["maxdiff_tasks"], start=1):
            b, w = r.get(f"md_{i}_best", "").strip(), r.get(f"md_{i}_worst", "").strip()
            if b in shown and w in shown and b != w:
                tasks.append(MaxDiffTask(shown=shown, best=b, worst=w))
    names = {m["id"]: m["text"] for m in q["maxdiff_items"]}
    maxdiff = [{"id": m.item, "text": names.get(m.item, m.item), "score": round(m.score, 3), "score_100": round(m.score_100, 1),
                "best": m.best, "worst": m.worst, "shown": m.shown, "rank": m.rank} for m in maxdiff_counts(tasks)] if tasks else []

    def col(name):
        out = []
        for r in rows:
            try:
                out.append(float(str(r.get(name, "")).replace(",", ".").replace(" ", "")))
            except ValueError:
                pass
        return out

    vw = None
    cols = [col(c) for c in VW_COLUMNS]
    if all(cols):
        v = van_westendorp(*cols)
        vw = {"pmc": v.pmc, "opp": v.opp, "ipp": v.ipp, "pme": v.pme, "acceptable_range": v.acceptable_range,
              "curves": {"prices": v.curves.prices, **v.curves.curves}}
    row.results = {"n": len(rows), "kano": kano, "maxdiff": maxdiff, "van_westendorp": vw}
    s.commit()
    publish(s, "WaveResultsImported", {"project_id": project_id, "n": len(rows)})
    return row.results


def demo_results_csv(s: Session, project_id: int, n: int = 120, seed: int = 7) -> bytes:
    """Синтетичні відповіді другої хвилі для демонстрації розрахунків. Позначаються як синтетичні в README."""
    q = _row(s, project_id).questionnaire
    if not q:
        raise ValueError("Спершу згенеруйте анкету другої хвилі")
    rnd = random.Random(seed)
    weights = {k["id"]: rnd.random() for k in q["kano"]}
    md_pref = {m["id"]: rnd.random() for m in q["maxdiff_items"]}
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=q["csv_columns"])
    w.writeheader()
    for i in range(n):
        r = {"respondent_id": f"W{i + 1:03d}"}
        for k in q["kano"]:
            p = weights[k["id"]]
            r[f"kano_{k['id']}_f"] = rnd.choices(KANO_ANSWERS, [p + .3, .2, .3, .1, .05])[0]
            r[f"kano_{k['id']}_d"] = rnd.choices(KANO_ANSWERS, [.02, .1, .4, .3, p + .1])[0]
        for t, shown in enumerate(q["maxdiff_tasks"], start=1):
            ranked = sorted(shown, key=lambda x: md_pref[x] + rnd.gauss(0, .25), reverse=True)
            r[f"md_{t}_best"], r[f"md_{t}_worst"] = ranked[0], ranked[-1]
        base = rnd.gauss(520, 110)
        r.update({"vw_too_cheap": round(base * .35), "vw_cheap": round(base * .6),
                  "vw_expensive": round(base * 1.15), "vw_too_expensive": round(base * 1.6)})
        w.writerow(r)
    return buf.getvalue().encode("utf-8")


def wave2(s: Session, project_id: int) -> dict:
    row = s.scalar(select(Wave2Row).where(Wave2Row.project_id == project_id))
    return {"questionnaire": row.questionnaire, "results": row.results} if row else {"questionnaire": {}, "results": {}}
