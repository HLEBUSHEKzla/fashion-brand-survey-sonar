"""Сигнали і рівні доказовості (А14). Рівень виставляє код, модель його лише пояснює."""
import json

from pydantic import BaseModel
from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.modules.analysis.api import theme_rows
from app.modules.coding.api import assignments
from app.modules.llm.api import get_gateway
from app.modules.methods.api import Evidence, evidence_level, signal_fragility, top_k_stability
from app.modules.prioritization.infrastructure.models import HypothesisCheckRow, SignalRow
from app.modules.survey_plan.api import get_plan
from app.shared.prompts import load_prompt


def build_signals(s: Session, project_id: int) -> int:
    rows = assignments(s, project_id)
    themes = theme_rows(s, project_id)
    signals, support = [], {}
    for th in themes:
        codes = set(th.code_ids)
        ev_rows = [a for a in rows if a.code_id in codes and a.stance == "for"]
        counter_rows = [a for a in rows if a.code_id in codes and a.stance == "against"]
        counter_ids = set(th.counter_fragment_ids or [])
        counter_rows += [a for a in rows if a.fragment_code in counter_ids and a not in counter_rows]
        counter_resp = {a.respondent for a in counter_rows}

        evidence = [Evidence(a.source_type, a.respondent, a.verified_source, True) for a in ev_rows]
        evidence += [Evidence(a.source_type, a.respondent, a.verified_source, False) for a in counter_rows]
        resp_list = [a.respondent for a in ev_rows]
        frag = signal_fragility(resp_list) if resp_list else None
        assess = evidence_level(evidence, loo_fragile=bool(frag and frag.fragile))
        support[th.key] = list({a.respondent for a in ev_rows} - counter_resp)

        seen, ev_out = set(), []
        for a in ev_rows:
            if a.fragment_code in seen:
                continue
            seen.add(a.fragment_code)
            ev_out.append({"fragment": a.fragment_code, "respondent": a.respondent, "quote": a.quote,
                           "source_type": a.source_type, "verified": a.verified_source, "code_id": a.code_id})
        signals.append(SignalRow(
            project_id=project_id, key=f"S{th.key[1:]}", theme_key=th.key, title=th.name, claim=th.claim,
            level=int(assess.level), level_label=assess.level.label, reasons=assess.reasons,
            n_respondents=assess.n_respondents, source_types=assess.source_types,
            counter_share=round(assess.counter_share, 3), evidence=ev_out,
            counter_evidence=[{"fragment": a.fragment_code, "respondent": a.respondent, "quote": a.quote} for a in counter_rows],
            fragility={"top_respondent": frag.top_respondent, "top_share": round(frag.top_share, 3), "fragile": frag.fragile,
                       "survives_each_removal": frag.survives_each_removal, "reasons": frag.reasons} if frag else {},
            nmf_supported=th.nmf_overlap >= 0.4, unknowns=th.unknowns,
        ))
    if support:
        stab = top_k_stability(support, k=min(5, len(support)))
        for sig in signals:
            sig.top_k_fragile = sig.theme_key in stab.fragile_signals
    s.execute(delete(SignalRow).where(SignalRow.project_id == project_id))
    s.add_all(signals)
    s.commit()
    return len(signals)


class HypothesisOut(BaseModel):
    hypothesis_id: str
    status: str  # supported | contradicted | not_enough
    signal_keys: list[str]
    explanation: str


class HypothesesOut(BaseModel):
    checks: list[HypothesisOut]


def compare_hypotheses(s: Session, project_id: int, run_id: int | None = None) -> int:
    """Гіпотези команди з'являються тільки тут, після того як аналіз уже зроблено наосліп."""
    plan = get_plan(s, project_id) or {}
    hyps = plan.get("hypotheses", [])
    sigs = list(s.query(SignalRow).filter(SignalRow.project_id == project_id))
    if not hyps or not sigs:
        return 0
    data = [{"key": x.key, "claim": x.claim, "level": x.level_label, "respondents": x.n_respondents,
             "counter_share": x.counter_share, "quotes": [e["quote"] for e in x.evidence[:3]]} for x in sigs]
    system, _ = load_prompt("prioritization", "hypotheses")
    user = (f"<signals>\n{json.dumps(data, ensure_ascii=False, indent=1)}\n</signals>\n"
            f"<hypotheses>\n{json.dumps(hyps, ensure_ascii=False, indent=1)}\n</hypotheses>\n"
            "Для кожної гіпотези визнач статус за сигналами і поверни результат за схемою.")
    res = get_gateway().run(task="prioritization.hypotheses", system=system, user=user, schema=HypothesesOut,
                            effort="low", max_tokens=8000, project_id=project_id, run_id=run_id)
    text = {h["id"]: h["text"] for h in hyps}
    s.execute(delete(HypothesisCheckRow).where(HypothesisCheckRow.project_id == project_id))
    s.add_all(HypothesisCheckRow(project_id=project_id, hypothesis_id=c.hypothesis_id, text=text.get(c.hypothesis_id, ""),
                                 status=c.status if c.status in ("supported", "contradicted", "not_enough") else "not_enough",
                                 signal_keys=c.signal_keys, explanation=c.explanation)
              for c in res.parsed.checks if c.hypothesis_id in text)
    s.commit()
    return len(res.parsed.checks)
