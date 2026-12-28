"""Скептик на іншій моделі (CoVe) і три альтернативи позиціонування."""
import json
from concurrent.futures import ThreadPoolExecutor

from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.modules.llm.api import ModelRole, get_gateway
from app.modules.prioritization.api import save_skeptic, signal_rows
from app.modules.projects.api import get_context
from app.modules.strategy.infrastructure.models import AlternativeRow
from app.shared.prompts import load_prompt

SKEPTIC_TOP = 8


class VerificationQA(BaseModel):
    question: str
    answer: str


class SkepticOut(BaseModel):
    verification: list[VerificationQA]
    alternative_explanations: list[str]
    verdict: str = Field(description="holds | weakens | fails")
    summary: str


def _skeptic_one(project_id: int, run_id: int | None, sig: dict) -> tuple[int, dict]:
    system, version = load_prompt("strategy", "skeptic")
    payload = {"claim": sig["claim"], "respondents": sig["n_respondents"], "source_types": sig["source_types"],
               "evidence": [{"id": e["fragment"], "respondent": e["respondent"], "quote": e["quote"]} for e in sig["evidence"][:14]],
               "counter_evidence": [{"id": e["fragment"], "quote": e["quote"]} for e in sig["counter_evidence"][:8]]}
    user = (f"<claim_with_evidence>\n{json.dumps(payload, ensure_ascii=False, indent=1)}\n</claim_with_evidence>\n"
            "Перевір висновок за методом CoVe і поверни вердикт за схемою.")
    res = get_gateway().run(task="strategy.skeptic", system=system, user=user, schema=SkepticOut, role=ModelRole.SKEPTIC,
                            effort="low", max_tokens=8000, project_id=project_id, run_id=run_id)
    out = res.parsed.model_dump()
    if out["verdict"] not in ("holds", "weakens", "fails"):
        out["verdict"] = "weakens"
    out["prompt_version"] = version
    return sig["id"], out


def run_skeptic(s: Session, project_id: int, run_id: int | None = None) -> int:
    """Скептик бачить висновок і докази, але не міркування аналітика."""
    sigs = [{"id": x.id, "claim": x.claim, "n_respondents": x.n_respondents, "source_types": x.source_types,
             "evidence": x.evidence, "counter_evidence": x.counter_evidence}
            for x in signal_rows(s, project_id)[:SKEPTIC_TOP]]
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(lambda sg: _skeptic_one(project_id, run_id, sg), sigs))
    for sid, verdict in results:
        save_skeptic(s, sid, verdict)
    return len(results)


class AlternativeOut(BaseModel):
    title: str
    segment: str
    needs: list[str]
    aesthetic: str
    gives_up: str = Field(description="від чого альтернатива свідомо відмовляється")
    signal_keys: list[str]
    hypotheses_used: list[str]
    risks: list[str]
    to_validate: list[str] = Field(description="що перевірити в другій хвилі")


class AlternativesOut(BaseModel):
    alternatives: list[AlternativeOut]
    insufficient_evidence: str | None = None


class CounterOut(BaseModel):
    title: str
    counter_arguments: list[str]


class CountersOut(BaseModel):
    items: list[CounterOut]


def build_alternatives(s: Session, project_id: int, run_id: int | None = None, competitors: list[dict] | None = None) -> int:
    ctx = get_context(s, project_id)
    sigs = signal_rows(s, project_id)
    data = [{"key": x.key, "claim": x.claim, "level": x.level_label, "respondents": x.n_respondents,
             "skeptic": (x.skeptic or {}).get("verdict"), "quotes": [e["quote"] for e in x.evidence[:2]]} for x in sigs]
    system, _ = load_prompt("strategy", "strategist")
    user = (f"<brand_dna>\n{ctx.brand_dna}\n</brand_dna>\n"
            f"<signals>\n{json.dumps(data, ensure_ascii=False, indent=1)}\n</signals>\n"
            + (f"<competitors>\n{json.dumps(competitors, ensure_ascii=False)}\n</competitors>\n" if competitors else "")
            + "Побудуй три альтернативи позиціонування і поверни їх за схемою.")
    res = get_gateway().run(task="strategy.alternatives", system=system, user=user, schema=AlternativesOut,
                            effort="medium", max_tokens=16000, project_id=project_id, run_id=run_id)
    alts = res.parsed.alternatives[:3]

    # контраргументи від скептика на іншій моделі
    sk_system, _ = load_prompt("strategy", "skeptic")
    sk_user = (f"<alternatives>\n{json.dumps([a.model_dump() for a in alts], ensure_ascii=False, indent=1)}\n</alternatives>\n"
               f"<signals>\n{json.dumps(data, ensure_ascii=False)}\n</signals>\n"
               "Для кожної альтернативи наведи 2–4 найсильніші контраргументи, що спираються на сигнали або на їхню відсутність.")
    counters = get_gateway().run(task="strategy.counterarguments", system=sk_system, user=sk_user, schema=CountersOut,
                                 role=ModelRole.SKEPTIC, effort="low", max_tokens=8000, project_id=project_id, run_id=run_id)
    by_title = {c.title: c.counter_arguments for c in counters.parsed.items}
    counter_list = [c.counter_arguments for c in counters.parsed.items]

    valid = {x.key for x in sigs if x.level >= 2}
    rows = []
    for i, a in enumerate(alts):
        rows.append(AlternativeRow(
            project_id=project_id, key="ABC"[i], title=a.title, segment=a.segment, needs=a.needs, aesthetic=a.aesthetic,
            gives_up=a.gives_up, signal_keys=[k for k in a.signal_keys if k in valid],
            hypotheses_used=a.hypotheses_used + [k for k in a.signal_keys if k not in valid],
            risks=a.risks, to_validate=a.to_validate,
            counter_arguments=by_title.get(a.title) or (counter_list[i] if i < len(counter_list) else []),
        ))
    s.execute(delete(AlternativeRow).where(AlternativeRow.project_id == project_id))
    s.add_all(rows)
    s.commit()
    return len(rows)


def alternatives(s: Session, project_id: int) -> list[dict]:
    rows = s.scalars(select(AlternativeRow).where(AlternativeRow.project_id == project_id).order_by(AlternativeRow.key))
    return [{c.name: getattr(r, c.name) for c in AlternativeRow.__table__.columns if c.name != "project_id"} for r in rows]
