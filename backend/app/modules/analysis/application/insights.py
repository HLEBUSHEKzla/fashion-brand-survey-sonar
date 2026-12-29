"""Глибинний шар (А7 і «Прихований шар» ТЗ). Модель знаходить, код перевіряє цитати й рахує."""
from collections import defaultdict

from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.modules.analysis.infrastructure.models import InsightsRow, ThemeRow, side
from app.modules.coding.api import assignments
from app.modules.ingestion.api import corpus_documents, fragments
from app.modules.llm.api import documents_block, get_gateway
from app.modules.methods.api import Ladder, is_verbatim, value_maps
from app.shared.events import answer
from app.shared.prompts import load_prompt


class QuoteRef(BaseModel):
    fragment_id: str
    quote: str


class SegmentOut(BaseModel):
    name: str
    description: str
    respondents: list[str]
    needs: list[str]
    pains: list[str]
    delights: list[str]
    price_note: str
    language: list[str] = Field(description="характерні слова цієї групи")
    evidence: list[QuoteRef] = Field(description="цитати щонайменше двох різних людей групи")


class LadderElement(BaseModel):
    text: str
    level: str = Field(description="A | C | V")


class LadderOut(BaseModel):
    fragment_id: str
    quote: str
    elements: list[LadderElement]


class GapOut(BaseModel):
    says_fragment: str
    says: str
    does_fragment: str
    does: str
    note: str


class LeadUserOut(BaseModel):
    fragment_id: str
    quote: str
    behaviour: str
    idea: str


class AestheticOut(BaseModel):
    left: str
    right: str
    position: int
    quotes: list[QuoteRef]


class InsightsOut(BaseModel):
    segments: list[SegmentOut]
    ladders: list[LadderOut]
    say_do_gaps: list[GapOut]
    lead_users: list[LeadUserOut]
    aesthetics: list[AestheticOut]
    insufficient_evidence: str | None = None


def build_insights(s: Session, project_id: int, run_id: int | None = None) -> dict:
    frags = sorted(fragments(s, project_id, limit=100000), key=lambda f: (f["respondent"], f["code"]))
    by_code = {f["code"]: f for f in frags}
    people = {f["respondent"] for f in frags}
    system, version = load_prompt("analysis", "insights")
    res = get_gateway().run(task="analysis.insights", system=system, schema=InsightsOut, effort="medium", max_tokens=24000,
                            user="Знайди глибинний шар у цих відповідях і поверни його за схемою.",
                            cached_context=documents_block(corpus_documents(frags)), project_id=project_id, run_id=run_id)
    out, dropped = res.parsed, 0

    def ok(fid: str, quote: str) -> bool:
        return fid in by_code and is_verbatim(quote, by_code[fid]["text"], case_sensitive=False)

    segments, taken = [], set()
    for sg in out.segments:
        members = [r for r in dict.fromkeys(sg.respondents) if r in people and r not in taken]
        quotes = [{"fragment": e.fragment_id, "quote": e.quote} for e in sg.evidence
                  if ok(e.fragment_id, e.quote) and by_code[e.fragment_id]["respondent"] in members]
        # сегмент без цитат щонайменше двох своїх людей — вигадка моделі, а не група
        if len({by_code[q["fragment"]]["respondent"] for q in quotes}) >= 2:
            taken |= set(members)
            segments.append({"key": f"G{len(segments) + 1}", **sg.model_dump(), "respondents": members, "evidence": quotes})
        else:
            dropped += 1
    ladders = []
    for ld in out.ladders:
        els = [e.model_dump() for e in ld.elements if e.level in ("A", "C", "V")]
        if ok(ld.fragment_id, ld.quote) and len(els) >= 2:
            ladders.append({"respondent": by_code[ld.fragment_id]["respondent"], "fragment": ld.fragment_id, "quote": ld.quote, "elements": els})
        else:
            dropped += 1
    gaps = []
    for g in out.say_do_gaps:
        same = ok(g.says_fragment, g.says) and ok(g.does_fragment, g.does) \
            and by_code[g.says_fragment]["respondent"] == by_code[g.does_fragment]["respondent"]
        if same:
            gaps.append({"respondent": by_code[g.says_fragment]["respondent"], **g.model_dump()})
        else:
            dropped += 1
    leads = []
    for lu in out.lead_users:
        if ok(lu.fragment_id, lu.quote):
            leads.append({"respondent": by_code[lu.fragment_id]["respondent"], "fragment": lu.fragment_id, "quote": lu.quote,
                          "behaviour": lu.behaviour, "idea": lu.idea})
        else:
            dropped += 1
    aesthetics = []
    for a in out.aesthetics:
        q = [{"fragment": x.fragment_id, "quote": x.quote} for x in a.quotes if ok(x.fragment_id, x.quote)]
        dropped += len(a.quotes) - len(q)
        if q:
            aesthetics.append({"left": a.left, "right": a.right, "position": max(-3, min(3, a.position)),
                               "respondents": len({by_code[x["fragment"]]["respondent"] for x in q}), "quotes": q})
    data = {"segments": segments, "ladders": ladders, "say_do_gaps": gaps, "lead_users": leads, "aesthetics": aesthetics,
            "insufficient_evidence": out.insufficient_evidence, "dropped_quotes": dropped, "prompt_version": version}
    s.execute(delete(InsightsRow).where(InsightsRow.project_id == project_id))
    s.add(InsightsRow(project_id=project_id, data=data))
    s.commit()
    return {"segments": len(segments), "ladders": len(ladders), "say_do_gaps": len(gaps), "lead_users": len(leads),
            "dropped_quotes": dropped}


def insights(s: Session, project_id: int) -> dict:
    row = s.scalar(select(InsightsRow).where(InsightsRow.project_id == project_id))
    data = dict(row.data) if row else {"segments": [], "ladders": [], "say_do_gaps": [], "lead_users": [], "aesthetics": [],
                                       "insufficient_evidence": None}
    ladders = [Ladder(x["respondent"], [(e["text"].strip().lower(), e["level"]) for e in x["elements"]]) for x in data["ladders"]]
    data["value_maps"] = {str(c): [{"source": k.source, "target": k.target, "direct": k.n_direct, "total": k.n_total} for k in links]
                          for c, links in value_maps(ladders).items()} if ladders else {}
    data["matrix"] = _matrix(s, project_id, data["segments"])
    return data


def _matrix(s: Session, project_id: int, segments: list[dict]) -> dict:
    """Матриця «респондент × тема»: скільки фрагментів людини підтримують тему."""
    themes = list(s.scalars(select(ThemeRow).where(ThemeRow.project_id == project_id).order_by(ThemeRow.id)))
    segment_of = {r: sg["name"] for sg in segments for r in sg["respondents"]}
    cells: dict[str, dict[str, set]] = defaultdict(lambda: defaultdict(set))
    for a in assignments(s, project_id):
        for t in themes:
            if side(t, a.code_id, a.stance) == "for":
                cells[a.respondent][t.key].add(a.fragment_code)
    return {"themes": [{"key": t.key, "name": t.name} for t in themes],
            "rows": [{"respondent": r, "segment": segment_of.get(r), "cells": {k: len(v) for k, v in sorted(c.items())}}
                     for r, c in sorted(cells.items())]}


def _facts(s: Session, payload: dict) -> dict:
    row = s.scalar(select(InsightsRow).where(InsightsRow.project_id == payload["project_id"]))
    return {"say_do_gaps": len(row.data.get("say_do_gaps", [])) if row else 0}


def _texts(s: Session, payload: dict) -> dict:
    """Де людина каже одне, а робить інше: дві цитати поруч."""
    row = s.scalar(select(InsightsRow).where(InsightsRow.project_id == payload["project_id"]))
    gaps = row.data.get("say_do_gaps", []) if row and payload["step"] == 2 else []
    return {"texts": [{"title": f"Слова і вчинки ({g['respondent']})", "text": f"Каже: «{g['says']}»\nРобить: «{g['does']}»"} for g in gaps[:5]]}


answer("JourneyFacts", _facts)
answer("JourneyTexts", _texts)
