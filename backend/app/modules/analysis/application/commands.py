"""Теми (А6), перехресна перевірка NMF і насичення (А5)."""
import json
from collections import defaultdict

from pydantic import BaseModel, Field
from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.modules.analysis.domain.topics import nmf_topics
from app.modules.analysis.infrastructure.models import SaturationRow, ThemeRow, TopicModelRow
from app.modules.coding.api import assignments, current_codebook
from app.modules.ingestion.api import fragments
from app.modules.llm.api import get_gateway
from app.modules.methods.api import guest_saturation
from app.shared.prompts import load_prompt

QUOTES_PER_CODE = 4


class ThemeOut(BaseModel):
    name: str
    claim: str = Field(description="тема як твердження, яке можна перевірити")
    description: str
    code_ids: list[str]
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
    system, _ = load_prompt("analysis", "themes")
    user = (f"<coded_data>\n{json.dumps(codes, ensure_ascii=False, indent=1)}\n</coded_data>\n"
            "Збери з цих кодів 5–9 тем і поверни їх за схемою.")
    res = get_gateway().run(task="analysis.themes", system=system, user=user, schema=ThemesOut, effort="medium",
                            max_tokens=16000, project_id=project_id, run_id=run_id)
    valid = {c["id"] for c in cb.codes}
    themes = []
    for i, t in enumerate(res.parsed.themes, start=1):
        themes.append(ThemeRow(project_id=project_id, key=f"T{i}", name=t.name, claim=t.claim, description=t.description,
                               code_ids=[c for c in t.code_ids if c in valid], counter_fragment_ids=t.counter_evidence_ids,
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
    words, dominant = nmf_topics([f["text"] for f in frags], k=max(len(themes), 4))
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
    s.execute(delete(TopicModelRow).where(TopicModelRow.project_id == project_id))
    s.add(TopicModelRow(project_id=project_id, topics=[
        {"topic": i, "words": w, "fragments": sum(1 for d in dominant if d == i)} for i, w in enumerate(words)]))
    s.commit()


def saturation(s: Session, project_id: int) -> dict:
    """Насичення рахуємо лише для інтерв'ю і розшифровок, у порядку їхніх кодів (порядок проведення)."""
    per_resp: dict[str, set[str]] = defaultdict(set)
    for a in assignments(s, project_id):
        if a.source_type in ("interview", "transcript") and a.stance == "for":
            per_resp[a.respondent].add(a.code_id)
    order = sorted(per_resp)
    data: dict = {"order": order}
    if len(order) >= 6:
        r = guest_saturation([per_resp[k] for k in order])
        data.update({"new_per_interview": r.new_per_interview, "reached": r.reached, "summary": r.summary,
                     "caveat": r.caveat, "steps": [st.__dict__ for st in r.steps]})
    else:
        data.update({"reached": False, "summary": f"Лише {len(order)} інтерв'ю: для оцінки насичення потрібно щонайменше 6."})
    s.execute(delete(SaturationRow).where(SaturationRow.project_id == project_id))
    s.add(SaturationRow(project_id=project_id, data=data))
    s.commit()
    return data
