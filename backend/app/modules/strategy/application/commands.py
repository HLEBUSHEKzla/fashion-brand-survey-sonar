"""Скептик на іншій моделі (CoVe) і три альтернативи позиціонування."""
import json
from concurrent.futures import ThreadPoolExecutor

from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.modules.llm.api import ModelRole, get_gateway
from app.modules.prioritization.api import apply_skeptic, closed_digest, quotes_of, signal_rows
from app.modules.projects.api import get_context
from app.modules.strategy.domain.business import business_card
from app.modules.strategy.infrastructure.models import AlternativeRow
from app.shared.prompts import load_prompt

SKEPTIC_TOP = 12  # усі сигнали, а не лише верхні: тем зазвичай 5–9


class VerificationQA(BaseModel):
    question: str
    answer: str


class SkepticOut(BaseModel):
    alternative_explanations: list[str]
    verdict: str = Field(description="holds | weakens | fails")
    summary: str


class ClaimQuestions(BaseModel):
    key: str
    questions: list[str]


class QuestionsOut(BaseModel):
    items: list[ClaimQuestions]


class AnswersOut(BaseModel):
    answers: list[VerificationQA]


def _call(project_id, run_id, task, prompt, user, schema, max_tokens=6000, goods=""):
    system, version = load_prompt("strategy", prompt, goods=goods)
    res = get_gateway().run(task=task, system=system, user=user, schema=schema, role=ModelRole.SKEPTIC, effort="low",
                            max_tokens=max_tokens, project_id=project_id, run_id=run_id)
    return res.parsed, version


def _skeptic_one(project_id: int, run_id: int | None, sig: dict, questions: list[str], goods: str) -> tuple[int, dict]:
    evidence = {"evidence": [{"id": e["fragment"], "respondent": e["respondent"], "quote": e["quote"],
                              **({"warning": e["weak"]} if e.get("weak") else {})} for e in sig["evidence"][:20]],
                "counter_evidence": [{"id": e["fragment"], "respondent": e["respondent"], "quote": e["quote"]}
                                     for e in sig["counter_evidence"][:12]]}
    quotes = json.dumps(evidence["evidence"] + evidence["counter_evidence"], ensure_ascii=False, indent=1)
    # відповідає, не знаючи висновку: інакше модель підганяє відповіді під нього
    answers, _ = _call(project_id, run_id, "strategy.skeptic_answers", "skeptic_answers",
                       f"<quotes>\n{quotes}\n</quotes>\n<questions>\n{json.dumps(questions, ensure_ascii=False)}\n</questions>\n"
                       "Дай відповідь на кожне питання лише за цими цитатами.", AnswersOut)
    qa = [x.model_dump() for x in answers.answers]
    payload = {"claim": sig["claim"], "respondents": sig["n_respondents"], "source_types": sig["source_types"],
               "share_in_sample": sig["share"], **evidence, "independent_answers": qa}
    out, version = _call(project_id, run_id, "strategy.skeptic", "skeptic",
                         f"<claim_with_evidence>\n{json.dumps(payload, ensure_ascii=False, indent=1)}\n</claim_with_evidence>\n"
                         "Зваж незалежні відповіді й докази та винеси вердикт за схемою.", SkepticOut, 8000, goods)
    d = out.model_dump()
    d["verification"] = qa
    if d["verdict"] not in ("holds", "weakens", "fails"):
        d["verdict"] = "weakens"
    d["prompt_version"] = version
    return sig["id"], d


def run_skeptic(s: Session, project_id: int, run_id: int | None = None) -> int:
    """Chain-of-Verification у варіанті factored: питання за висновком → відповіді без висновку → вердикт."""
    sigs = [{"id": x.id, "key": x.key, "claim": x.claim, "n_respondents": x.n_respondents, "source_types": x.source_types,
             "evidence": x.evidence, "counter_evidence": x.counter_evidence, "share": (x.extra or {}).get("share")}
            for x in signal_rows(s, project_id)[:SKEPTIC_TOP]]
    if not sigs:
        return 0
    claims = json.dumps([{"key": x["key"], "claim": x["claim"]} for x in sigs], ensure_ascii=False, indent=1)
    asked, _ = _call(project_id, run_id, "strategy.skeptic_questions", "skeptic_questions",
                     f"<claims>\n{claims}\n</claims>\nСклади перевірочні питання до кожного висновку.", QuestionsOut)
    questions = {i.key: i.questions[:5] for i in asked.items}
    goods = get_context(s, project_id).goods
    default = ["Скільки різних людей кажуть про це і чи є ті, хто каже протилежне?"]
    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(lambda sg: _skeptic_one(project_id, run_id, sg, questions.get(sg["key"]) or default, goods), sigs))
    for sid, verdict in results:
        apply_skeptic(s, sid, verdict)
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
             "skeptic": (x.skeptic or {}).get("verdict"), "brand_fit": (x.extra or {}).get("brand_fit"), "quotes": [e["quote"] for e in x.evidence[:2]]} for x in sigs]
    system, _ = load_prompt("strategy", "strategist", goods=get_context(s, project_id).goods)
    user = (f"<brand_dna>\n{ctx.brand_dna}\n</brand_dna>\n"
            f"<signals>\n{json.dumps(data, ensure_ascii=False, indent=1)}\n</signals>\n"
            + (f"<closed_answers>\n{digest}\n</closed_answers>\n" if (digest := closed_digest(s, project_id)) else "")
            + (f"<competitors>\n{json.dumps(competitors, ensure_ascii=False)}\n</competitors>\n" if competitors else "")
            + "Побудуй три альтернативи позиціонування і поверни їх за схемою.")
    res = get_gateway().run(task="strategy.alternatives", system=system, user=user, schema=AlternativesOut,
                            effort="medium", max_tokens=16000, project_id=project_id, run_id=run_id)
    alts = res.parsed.alternatives[:3]

    # контраргументи від скептика на іншій моделі
    sk_system, _ = load_prompt("strategy", "skeptic", goods=get_context(s, project_id).goods)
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
    sigs = signal_rows(s, project_id, include_rejected=True)
    out = []
    for r in rows:
        d = {c.name: getattr(r, c.name) for c in AlternativeRow.__table__.columns if c.name != "project_id"}
        d["support"] = [{"key": x.key, "title": x.title, "level_label": x.level_label, "rejected": (x.review or {}).get("status") == "rejected",
                         **quotes_of([x], [x.key])} for x in sigs if x.key in r.signal_keys]
        out.append(d)
    return out


def save_business(s: Session, project_id: int, key: str, data: dict) -> dict:
    row = s.scalar(select(AlternativeRow).where(AlternativeRow.project_id == project_id, AlternativeRow.key == key))
    if row is None:
        raise KeyError(key)
    row.business_card = business_card(data)
    s.commit()
    return row.business_card
