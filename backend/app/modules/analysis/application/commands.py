"""Теми (А6), перехресна перевірка NMF і насичення (А5)."""
import json
from collections import defaultdict

from pydantic import BaseModel, Field
from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.modules.projects.api import get_context
from app.modules.analysis.domain.chance import discovery_curve, overlap_threshold
from app.modules.analysis.domain.topics import nmf_topics
from app.modules.analysis.infrastructure.models import SaturationRow, ThemeRow, TopicModelRow
from app.modules.coding.api import assignments, current_codebook, new_code_notes
from app.modules.ingestion.api import fragments
from app.modules.llm.api import get_gateway
from app.shared.prompts import load_prompt

QUOTES_PER_CODE = 4


class ThemeOut(BaseModel):
    name: str
    claim: str = Field(description="тема як твердження, яке можна перевірити")
    description: str
    code_ids: list[str] = Field(description="коди людей, які погодилися б із твердженням")
    opposing_code_ids: list[str] = Field(default=[], description="коди людей, які сказали б протилежне")
    counter_evidence_ids: list[str] = Field(description="id фрагментів, що суперечать темі")
    counter_note: str
    unknowns: str


class ThemesOut(BaseModel):
    themes: list[ThemeOut]
    insufficient_evidence: str | None = None


def build_themes(s: Session, project_id: int, run_id: int | None = None) -> int:
    cb = current_codebook(s, project_id)
    rows = assignments(s, project_id)
    if not rows:
        raise ValueError("Немає закодованих фрагментів")
    resp_for, resp_against = defaultdict(set), defaultdict(set)
    quotes, counters = defaultdict(list), defaultdict(list)
    for a in rows:
        if a.stance == "for":
            resp_for[a.code_id].add(a.respondent)
            if len(quotes[a.code_id]) < QUOTES_PER_CODE and a.respondent not in {q["respondent"] for q in quotes[a.code_id]}:
                quotes[a.code_id].append({"fragment": a.fragment_code, "respondent": a.respondent, "quote": a.quote})
        else:
            resp_against[a.code_id].add(a.respondent)
            counters[a.code_id].append({"fragment": a.fragment_code, "quote": a.quote})

    codes = []
    for c in cb.codes:
        if not resp_for.get(c["id"]):
            continue
        codes.append({"id": c["id"], "name": c["name"], "definition": c["definition"],
                      "respondents": len(resp_for[c["id"]]), "respondents_against": len(resp_against[c["id"]]),
                      "quotes": quotes[c["id"]], "counter": counters[c["id"]][:4]})
    codes.sort(key=lambda c: -c["respondents"])
    system, _ = load_prompt("analysis", "themes", goods=get_context(s, project_id).goods)
    user = (f"<coded_data>\n{json.dumps(codes, ensure_ascii=False, indent=1)}\n</coded_data>\n"
            "Збери з цих кодів 7–14 тем і поверни їх за схемою.")
    res = get_gateway().run(task="analysis.themes", system=system, user=user, schema=ThemesOut, effort="medium",
                            max_tokens=16000, project_id=project_id, run_id=run_id)
    valid = {c["id"] for c in cb.codes}
    themes = []
    # тема без жодної цитати «за» не має на що спертися, тому далі не йде
    grounded = [t for t in res.parsed.themes if any(resp_for.get(c) for c in t.code_ids)]
    for i, t in enumerate(grounded, start=1):
        themes.append(ThemeRow(project_id=project_id, key=f"T{i}", name=t.name, claim=t.claim, description=t.description,
                               code_ids=[c for c in t.code_ids if c in valid],
                               opposing_code_ids=[c for c in t.opposing_code_ids if c in valid and c not in t.code_ids], counter_fragment_ids=t.counter_evidence_ids,
                               counter_note=t.counter_note, unknowns=t.unknowns))
    s.execute(delete(ThemeRow).where(ThemeRow.project_id == project_id))
    s.add_all(themes)
    s.commit()
    cross_check(s, project_id)
    saturation(s, project_id)
    return len(themes)


def cross_check(s: Session, project_id: int) -> None:
    """Для кожної теми шукаємо тему NMF, у якій домінує найбільша частка її фрагментів."""
    frags = fragments(s, project_id, limit=100000)
    if len(frags) < 10:
        return
    themes = list(s.query(ThemeRow).filter(ThemeRow.project_id == project_id))
    words, dominant = nmf_topics([f["text"] for f in frags], k=max(len(themes), 4), goods=get_context(s, project_id).category)
    topic_of = {f["id"]: t for f, t in zip(frags, dominant)}
    frag_by_code = defaultdict(set)
    for a in assignments(s, project_id):
        if a.stance == "for":
            frag_by_code[a.code_id].add(a.fragment_id)
    for th in themes:
        ids = set().union(*(frag_by_code[c] for c in th.code_ids)) if th.code_ids else set()
        counts = defaultdict(int)
        for fid in ids:
            if topic_of.get(fid, -1) >= 0:
                counts[topic_of[fid]] += 1
        if counts:
            best = max(counts, key=counts.get)
            th.nmf_topic, th.nmf_overlap, th.nmf_words = best, round(counts[best] / len(ids), 3), words[best]
            th.nmf_threshold = round(overlap_threshold(dominant, len(ids)), 3)
    s.execute(delete(TopicModelRow).where(TopicModelRow.project_id == project_id))
    s.add(TopicModelRow(project_id=project_id, topics=[
        {"topic": i, "words": w, "fragments": sum(1 for d in dominant if d == i)} for i, w in enumerate(words)]))
    s.commit()


TAIL = 2  # скільки останніх розмов порівнюємо з початком


def saturation(s: Session, project_id: int) -> dict:
    """Крива нових кодів по розмовах.

    Кодбук складено з того самого корпусу до кодування, тому крива завжди вирівнюється охочіше, ніж слід.
    Через це враховуємо й нові коди, які кодувальник запропонував поза кодбуком, усереднюємо за випадковим
    порядком розмов і ніколи не оголошуємо насичення досягнутим.
    """
    per_resp: dict[str, set[str]] = defaultdict(set)
    talk = {f["code"]: f["respondent"] for f in fragments(s, project_id, limit=100000) if f["source_type"] in ("interview", "transcript")}
    for a in assignments(s, project_id):
        if a.fragment_code in talk and a.stance == "for":
            per_resp[a.respondent].add(a.code_id)
    outside = 0
    for frag, name in new_code_notes(s, project_id):
        if frag in talk:
            per_resp[talk[frag]].add(f"new:{name.lower()}")
            outside += 1
    order = sorted(per_resp)
    data: dict = {"order": order, "reached": False, "outside_codebook": outside}
    if len(order) >= 6:
        curve = discovery_curve([per_resp[k] for k in order])
        first, tail = sum(curve[:4]), sum(curve[-TAIL:])
        share = tail / first if first else 0
        trend = "нові думки майже перестали з'являтися" if share <= 0.05 else "нові думки ще з'являються, варто провести більше розмов"
        data.update({
            "new_per_interview": curve, "tail_share": round(share, 3),
            "summary": f"Останні {TAIL} з {len(order)} розмов у середньому дають {share:.0%} нових кодів відносно перших чотирьох: {trend}.",
            "caveat": "Крива усереднена за 500 випадковими порядками розмов. Кодбук складено з цих самих даних, "
                      "тому це ознака стабілізації, а не доказ насичення."})
    else:
        data["summary"] = f"Лише {len(order)} розмов: для такої оцінки потрібно щонайменше 6."
    s.execute(delete(SaturationRow).where(SaturationRow.project_id == project_id))
    s.add(SaturationRow(project_id=project_id, data=data))
    s.commit()
    return data
