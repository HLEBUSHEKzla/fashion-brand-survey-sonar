"""Сигнали і рівні доказовості (А14). Рівень виставляє код, модель його лише пояснює."""
import json

from statistics import median

from pydantic import BaseModel
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.modules.analysis.api import nmf_supported, side, theme_rows
from app.modules.coding.api import assignments
from app.modules.ingestion.api import corpus_documents, data_quality, duplicates, fragments, respondents, suspicious
from app.modules.llm.api import LLMOutputError, ModelRole, documents_block, get_gateway
from app.modules.methods.api import (
    Concern,
    Evidence,
    confidence,
    evidence_level,
    is_verbatim,
    LABELS,
    min_supporters,
    paired_p_value,
    removal_margin,
    signal_fragility,
    top_k_frequency,
    wilson_interval,
)
from app.modules.prioritization.application.behavior import follow_claim, tests_of
from app.modules.prioritization.application.closed import check_hypotheses
from app.modules.prioritization.domain.claims import CEILING, KIND_LABELS, ceiling, final_level, guess_kind
from app.modules.prioritization.infrastructure.models import HypothesisCheckRow, SignalRow
from app.modules.projects.api import get_context
from app.modules.survey_plan.api import biased_questions, get_plan, question_index
from app.shared.db import SessionLocal
from app.shared.events import collect, publish, subscribe
from app.shared.prompts import load_prompt


LEVEL_LABELS = {1: "гіпотеза", 2: "сигнал", 3: "підтверджено", 4: "перевірено поведінкою"}
COMPONENTS = {"method": "методичні обмеження", "coherence": "узгодженість", "adequacy": "достатність даних", "relevance": "релевантність"}
OWN_STORY_WORDS = 8  # коротша відповідь на навідне питання — згода, а не розповідь; проєктне рішення
CONFIRM_BATCH = 40
TOP_STABLE = 0.8  # проєктне рішення: у топі щонайменше у 80% повторних вибірок
KANO = ("must_be", "one_dimensional", "attractive", "indifferent", "unknown")
FIT = ("core", "compatible", "conflict", "unknown")


# ---------- пошук спростувань ----------

class Refutation(BaseModel):
    fragment_id: str
    quote: str


class ThemeRefutations(BaseModel):
    key: str
    refutations: list[Refutation]


class DisconfirmOut(BaseModel):
    items: list[ThemeRefutations]


class RefutationCheck(BaseModel):
    index: int
    contradicts: bool


class ConfirmOut(BaseModel):
    checks: list[RefutationCheck]


def find_refutations(s: Session, project_id: int, run_id: int | None = None) -> dict[str, list[dict]]:
    """Інша модель перечитує весь корпус з єдиною метою: знайти протилежний досвід (negative case analysis)."""
    themes = theme_rows(s, project_id)
    frags = sorted(fragments(s, project_id, limit=100000), key=lambda f: (f["respondent"], f["code"]))
    by_code = {f["code"]: f for f in frags}
    claims = [{"key": t.key, "claim": t.claim} for t in themes]
    system, _ = load_prompt("prioritization", "disconfirm")
    user = f"<claims>\n{json.dumps(claims, ensure_ascii=False, indent=1)}\n</claims>\nЗнайди спростування кожного висновку і поверни за схемою."
    res = get_gateway().run(task="prioritization.disconfirm", system=system, user=user, schema=DisconfirmOut, role=ModelRole.SKEPTIC,
                            effort="medium", max_tokens=16000, cached_context=documents_block(corpus_documents(frags)),
                            project_id=project_id, run_id=run_id)
    out: dict[str, list[dict]] = {}
    for item in res.parsed.items:
        out[item.key] = [{"fragment": r.fragment_id, "respondent": by_code[r.fragment_id]["respondent"], "quote": r.quote,
                          "source_type": by_code[r.fragment_id]["source_type"], "origin": "disconfirm"}
                         for r in item.refutations
                         if r.fragment_id in by_code and is_verbatim(r.quote, by_code[r.fragment_id]["text"], case_sensitive=False)]
    return confirm_refutations(out, {t.key: t.claim for t in themes}, by_code, project_id, run_id)


def confirm_refutations(found: dict[str, list[dict]], claims: dict[str, str], by_code: dict[str, dict],
                        project_id: int, run_id: int | None) -> dict[str, list[dict]]:
    """Цитата «проти» рахується, лише коли її підтвердила друга модель: на малій вибірці одна хибна знижує рівень."""
    flat = [(key, r) for key, items in found.items() for r in items if key in claims]
    if not flat:
        return found
    cases = [{"index": i, "claim": claims[key], "question": by_code[r["fragment"]]["context"],
              "answer": by_code[r["fragment"]]["text"], "quote": r["quote"]} for i, (key, r) in enumerate(flat)]
    system, _ = load_prompt("prioritization", "confirm")
    keep: set[int] = set()
    for start in range(0, len(cases), CONFIRM_BATCH):
        res = get_gateway().run(task="prioritization.confirm", system=system, schema=ConfirmOut, effort="low", max_tokens=6000,
                                user=f"<cases>\n{json.dumps(cases[start:start + CONFIRM_BATCH], ensure_ascii=False, indent=1)}\n</cases>\n"
                                     "Перевір кожен випадок.", project_id=project_id, run_id=run_id)
        keep |= {c.index for c in res.parsed.checks if c.contradicts}
    out: dict[str, list[dict]] = {key: [] for key in found}
    for i, (key, r) in enumerate(flat):
        if i in keep:
            out[key].append(r)
    return out


# ---------- сигнали ----------

def build_signals(s: Session, project_id: int, refutations: dict[str, list[dict]] | None = None, run_id: int | None = None) -> int:
    rows = assignments(s, project_id)
    themes = theme_rows(s, project_id)
    frags = {f["code"]: f for f in fragments(s, project_id, limit=100000)}
    biased = biased_questions(s, project_id)
    dup = duplicates(s, project_id)  # повтор чужої анкети рахується як та сама людина
    person = lambda r: dup.get(r, r)  # noqa: E731
    quality = data_quality(s, project_id, question_index(get_plan(s, project_id)))
    flagged = {r["code"] for r in quality["respondents"] if suspicious(r["flags"])}
    knows = {r["code"]: r["audience"] for r in respondents(s, project_id)}
    corrected = {x.claim: x.claim_kind for x in s.scalars(select(SignalRow).where(SignalRow.project_id == project_id)) if x.kind_by == "person"}

    def weak_reason(a) -> str:
        """Чому цитата не додає прихильника. Власна розповідь у відповідь на навідне питання лишається доказом."""
        if a.review == "accepted":
            return ""
        if a.prompted:
            return "лише згода з підказкою в самому питанні"
        f = frags.get(a.fragment_code, {})
        if f.get("question_id") in biased and len(f["text"].split()) < OWN_STORY_WORDS:
            return biased[f["question_id"]]
        return ""

    sample = {person(f["respondent"]) for f in frags.values()}
    noise_floor = max(3, min_supporters(len(sample)))
    signals, support = [], {}
    for th in themes:
        ev_rows = [a for a in rows if side(th, a.code_id, a.stance) == "for"]
        if not ev_rows:
            continue  # теза без жодної дослівної цитати не стає сигналом
        for_fragments = {a.fragment_code for a in ev_rows}
        counter = {a.fragment_code: {"fragment": a.fragment_code, "respondent": a.respondent, "quote": a.quote,
                                     "source_type": a.source_type, "origin": "coding"}
                   for a in rows if side(th, a.code_id, a.stance) == "against"}
        for fid in th.counter_fragment_ids or []:
            f = frags.get(fid)
            if f and fid not in counter and fid not in for_fragments:
                counter[fid] = {"fragment": fid, "respondent": f["respondent"], "quote": f["text"][:300],
                                "source_type": f["source_type"], "origin": "themes"}
        for r in (refutations or {}).get(th.key, []):
            counter.setdefault(r["fragment"], r)

        # копії анкети не додають ні людей, ні цитат: з однакових відповідей на те саме питання лишається одна
        same = lambda who, fid: (person(who), frags.get(fid, {}).get("question_id") or fid)  # noqa: E731
        unique = list({same(a.respondent, a.fragment_code): a for a in reversed(ev_rows)}.values())
        against = list({same(c["respondent"], c["fragment"]): c for c in counter.values()}.values())
        evidence = [Evidence(a.source_type, person(a.respondent), a.verified_source, True, bool(weak_reason(a))) for a in unique]
        evidence += [Evidence(c["source_type"], person(c["respondent"]), True, False) for c in against]
        ev_people = [a.respondent for a in unique] + [c["respondent"] for c in against]
        solid = [e.respondent_id for e in evidence if e.supports and not e.weak]
        frag = signal_fragility(solid) if solid else None
        # люди, у чиєму кодуванні зійшлися обидва кодувальники або яке підтвердила людина
        agreed = {person(a.respondent) for a in ev_rows
                  if not weak_reason(a) and ((a.confidence or 1) >= 1 or a.review == "accepted")}
        human = {person(a.respondent) for a in ev_rows if a.review == "accepted"}
        assess = evidence_level(evidence)
        noisy = assess.level > 1 and len(agreed) < noise_floor and len(human) < 3
        reasons = list(assess.reasons)
        level = int(assess.level)
        if noisy:
            level = 1
            reasons.append(f"Обидва кодувальники зійшлися лише на {len(agreed)} людях. За {len(sample)} респондентів стільки збігів "
                           f"може дати й похибка кодування (поріг {noise_floor}). Перегляньте цитати: підтверджені людиною порога не потребують.")
        clean = [e for e, code in zip(evidence, ev_people) if code not in flagged]
        without = evidence_level(clean) if flagged & set(ev_people) else None
        people = set(solid)
        counter_people = {person(c["respondent"]) for c in counter.values()}
        support[th.key] = list(people - counter_people)
        # скільки людей мали б помилитися, щоб висновок утратив рівень
        holds = lambda left, ev=evidence, need=level: int(evidence_level([e for e in ev if e.respondent_id in left]).level) >= need  # noqa: E731
        everyone = {e.respondent_id for e in evidence}
        # окремо для кожного рівня: стеля може показати нижчий, ніж дають слова
        margins = {n: removal_margin(sorted(people), lambda left, ev=everyone, ppl=people, need=n: holds((ev - ppl) | left, need=need)) for n in range(2, level + 1)}
        low, high = wilson_interval(len(people), len(sample)) if sample else (0.0, 0.0)

        seen, ev_out = set(), []
        for a in sorted(ev_rows, key=lambda a: -(a.confidence or 1)):
            if a.fragment_code in seen:
                continue
            seen.add(a.fragment_code)
            ev_out.append({"fragment": a.fragment_code, "respondent": a.respondent, "quote": a.quote,
                           "source_type": a.source_type, "verified": a.verified_source, "code_id": a.code_id,
                           "confidence": a.confidence, "weak": weak_reason(a)})
        signals.append(SignalRow(
            project_id=project_id, key=f"S{th.key[1:]}", theme_key=th.key, title=th.name, claim=th.claim,
            level=level, level_label=LEVEL_LABELS[level], reasons=reasons,
            n_respondents=assess.n_respondents, source_types=assess.source_types,
            counter_share=round(assess.counter_share, 3), evidence=ev_out, counter_evidence=list(counter.values()),
            fragility={"top_respondent": frag.top_respondent, "top_share": round(frag.top_share, 3), "fragile": frag.fragile,
                       "survives_each_removal": frag.survives_each_removal, "reasons": frag.reasons} if frag else {},
            nmf_supported=nmf_supported(th), unknowns=th.unknowns, review={},
            claim_kind=corrected.get(th.claim) or guess_kind(th.claim), kind_by="person" if th.claim in corrected else "code",
            extra={"words_level": level, "margin": {"people": margins.get(level, 0), "of": len(people)}, "margins": margins, "audience": _audience(people, knows),
                   "share": {"k": len(people), "n": len(sample), "value": round(len(people) / len(sample), 3) if sample else 0,
                             "low": round(low, 3), "high": round(high, 3)},
                   "counter_check": {"searched": refutations is not None, "fragments": len(frags), "respondents": len(sample),
                                     "found": len(counter_people)},
                   "sensitivity": {"excluded": sorted(flagged & set(ev_people)), "level": int(without.level),
                                   "level_label": without.level.label, "n_respondents": without.n_respondents,
                                   "changed": int(without.level) < level} if without else None,
                   "people": sorted(people), "agreed": len(agreed), "noise_floor": noise_floor,
                   "unverified": sum(1 for a in ev_rows if not a.verified_source), "flagged": len(flagged & {a.respondent for a in ev_rows}),
                   "weak_evidence": sum(1 for e in evidence if e.weak)},
        ))
    if support:
        # топ — верхня половина тем (не більше п'яти), інакше в «топ» потрапили б майже всі
        k = min(5, max(1, len(support) // 2))
        ranked = sorted(support, key=lambda key: -len(support[key]))[:k]
        freq = top_k_frequency(support, sorted(sample), k)
        for sig in signals:
            sig.top_k_fragile = sig.theme_key in ranked and freq[sig.theme_key] < TOP_STABLE
            sig.extra = {**sig.extra, "top": {"k": k, "frequency": round(freq[sig.theme_key], 2)}}
    _rank_ties(signals)
    _name_kinds(signals, project_id, run_id)
    for sig in signals:
        settle(s, sig)
    update_confidence(s, signals)
    s.execute(delete(SignalRow).where(SignalRow.project_id == project_id))
    s.add_all(signals)
    s.commit()
    return len(signals)


def _audience(people: set[str], knows: dict[str, str]) -> dict:
    kinds = [knows.get(p, "") for p in people]
    return {"own": kinds.count("own"), "strangers": kinds.count("strangers"), "unknown": kinds.count("")}


class KindOut(BaseModel):
    key: str
    kind: str


class KindsOut(BaseModel):
    items: list[KindOut]


def _name_kinds(sigs: list[SignalRow], project_id: int, run_id: int | None) -> None:
    """Вид твердження пропонує модель. Без неї лишається здогад за словами, а виправлене людиною не чіпаємо."""
    todo = [x for x in sigs if x.kind_by != "person"]
    if not todo:
        return
    system, _ = load_prompt("prioritization", "kinds")
    data = [{"key": x.key, "claim": x.claim} for x in todo]
    try:
        res = get_gateway().run(task="prioritization.kinds", system=system, schema=KindsOut, effort="low", max_tokens=4000,
                                user=f"<claims>\n{json.dumps(data, ensure_ascii=False, indent=1)}\n</claims>\nВизнач вид кожного твердження.",
                                project_id=project_id, run_id=run_id)
    except LLMOutputError:
        return
    named = {i.key: i.kind for i in res.parsed.items if i.kind in KIND_LABELS}
    for x in todo:
        if x.key in named:
            x.claim_kind, x.kind_by = named[x.key], "model"


# ---------- рівень: слова, вчинки, стеля ----------

def words_level(row: SignalRow) -> int:
    """Рівень за словами, до стелі. У старих записів він збігається з показаним."""
    return (row.extra or {}).get("words_level") or min(row.level, 3)


def settle(s: Session, row: SignalRow) -> None:
    """Показаний рівень складається зі слів, перевірок вчинком і стелі за видом твердження."""
    tests = [{"rung": t.rung, "audience": t.audience, "outcome": t.outcome, "one_detail": bool(t.one_detail)} for t in tests_of(s, row.project_id, row.claim)]
    aud = (row.extra or {}).get("audience") or {}
    own_only = bool(aud.get("own")) and not aud.get("strangers")  # людина без позначки незнайомою не вважається
    cap = ceiling(row.claim_kind or guess_kind(row.claim), [t for t in tests if t["outcome"] == "passed"], own_only)
    base = words_level(row)
    row.level = final_level(base, tests, cap["level"])
    row.level_label = LEVEL_LABELS[row.level]
    kept = [r for r in row.reasons or [] if not r.startswith(CEILING)]
    capped = base > row.level and not any(t["outcome"] == "failed" for t in tests)
    row.reasons = [*kept, f"{CEILING}{LEVEL_LABELS[cap['level']]}, бо {cap['reason']}."] if capped else kept
    set_extra(row, words_level=base, ceiling={**cap, "label": LEVEL_LABELS[cap["level"]]}, own_only=own_only)


def set_kind(s: Session, project_id: int, signal_id: int, kind: str) -> None:
    x = s.get(SignalRow, signal_id)
    if x is None or x.project_id != project_id:
        raise KeyError(signal_id)
    if kind not in KIND_LABELS:
        raise ValueError(f"Вид твердження: {', '.join(KIND_LABELS.values())}")
    x.claim_kind, x.kind_by = kind, "person"
    settle(s, x)
    s.commit()


def resettle(s: Session, project_id: int, claim: str | None = None) -> None:
    """Перерахувати рівні після тесту або після того, як людей позначили своїми чи незнайомими."""
    knows = {r["code"]: r["audience"] for r in respondents(s, project_id)}
    sigs = list(s.scalars(select(SignalRow).where(SignalRow.project_id == project_id)))
    for x in sigs:
        if claim is None or x.claim == claim:
            set_extra(x, audience=_audience(set((x.extra or {}).get("people", [])), knows))
            settle(s, x)
    update_confidence(s, sigs)
    s.commit()


def _on_audience(p: dict) -> None:
    with SessionLocal() as s:
        resettle(s, p["project_id"])


subscribe("AudienceChanged", _on_audience)


def _rank_ties(signals: list[SignalRow]) -> None:
    """Сусідні за кількістю людей теми порівнюємо парно: без значущої різниці порядок між ними не заявляємо."""
    ranked = sorted(signals, key=lambda x: -x.n_respondents)
    for a, b in zip(ranked, ranked[1:]):
        pa, pb = set(a.extra["people"]), set(b.extra["people"])
        p = paired_p_value(len(pa - pb), len(pb - pa))
        a.extra = {**a.extra, "next": {"key": b.key, "p": round(p, 3), "distinct": p < 0.05}}


def _concerns(x: SignalRow) -> list[Concern]:
    e = x.extra or {}
    n_ev = max(1, len(x.evidence))
    out = []
    if e.get("weak_evidence"):
        out.append(Concern("method", e["weak_evidence"] * 3 >= n_ev, f"Відповідей на навідні питання: {e['weak_evidence']}."))
    if e.get("unverified"):
        out.append(Concern("method", e["unverified"] * 2 >= n_ev, f"Цитат з незвірених розшифровок: {e['unverified']}."))
    if (e.get("sensitivity") or {}).get("changed"):
        out.append(Concern("method", True, "Без анкет із сумнівною якістю рівень нижчий."))
    if x.counter_share:
        out.append(Concern("coherence", x.counter_share >= 0.25, f"Протилежний досвід має {x.counter_share:.0%} тих, хто висловився."))
    verdict = (x.skeptic or {}).get("verdict")
    if verdict in ("weakens", "fails"):
        out.append(Concern("coherence", True, "Скептик: висновок ширший за докази." if verdict == "weakens" else "Скептик: докази його не підтримують."))
    if e.get("agreed", 0) < e.get("noise_floor", 3):
        out.append(Concern("adequacy", True, f"Обидва кодувальники зійшлися лише на {e.get('agreed', 0)} людях (поріг {e.get('noise_floor', 3)})."))
    if (x.fragility or {}).get("fragile"):
        out.append(Concern("adequacy", not x.fragility.get("survives_each_removal"), "Більшість цитат дала одна людина."))
    one_method = not {"form", "survey"} & set(x.source_types) or not {"interview", "transcript"} & set(x.source_types)
    out.append(Concern("relevance", one_method, "Вибірка невипадкова" + (" і докази зібрано одним методом." if one_method else ": висновок стосується цих респондентів.")))
    return out


def update_confidence(s: Session, sigs: list[SignalRow]) -> None:
    """Чуже дослідження, що суперечить висновку, рівня не змінює, а довіру знижує на один крок."""
    outside = _outside(s, sigs[0].project_id) if sigs else {}
    for x in sigs:
        cs = _concerns(x)
        label = confidence(cs)
        notes = [{"component": COMPONENTS[c.component], "serious": c.serious, "reason": c.reason} for c in cs]
        note = outside.get(x.claim)
        if note:
            label = LABELS[max(0, LABELS.index(label) - 1)]
            notes.append({"component": "чужі дослідження", "serious": True, "reason": note})
        set_extra(x, confidence={"label": label, "concerns": notes})


def _on_outside(p: dict) -> None:
    """Звірка з дослідженнями завершилась: переглянути довіру до висновків, яким вона суперечить."""
    with SessionLocal() as s:
        sigs = list(s.scalars(select(SignalRow).where(SignalRow.project_id == p["project_id"])))
        update_confidence(s, sigs)
        s.commit()


def _outside(s: Session, project_id: int) -> dict[str, str]:
    return {k: v for part in collect(s, "ExternalContradictions", {"project_id": project_id}) for k, v in part.items()}


subscribe("ExternalEvidenceChecked", _on_outside)


def set_extra(row: SignalRow, **fields) -> None:
    row.extra = {**(row.extra or {}), **fields}


def set_level(s: Session, row: SignalRow, level: int, reason: str) -> None:
    """Змінює рівень за словами. Стеля й перевірки вчинком накладаються поверх нього."""
    set_extra(row, words_level=min(level, 3))
    row.reasons = [*row.reasons, reason]
    settle(s, row)


def apply_skeptic(s: Session, signal_id: int, verdict: dict) -> None:
    """Скептик може лише знизити рівень. Підняти його здатні тільки нові дані."""
    row = s.get(SignalRow, signal_id)
    row.skeptic = verdict
    if verdict["verdict"] == "fails" and words_level(row) > 1:
        set_level(s, row, 1, "Скептик: докази не підтримують висновок у такому формулюванні — рівень знижено до гіпотези.")
    elif verdict["verdict"] == "weakens" and words_level(row) > 2:
        set_level(s, row, 2, "Скептик: висновок ширший за докази — «підтверджено» знято.")
    s.commit()


# ---------- бренд, пріоритет, реакції ----------

class Reaction(BaseModel):
    action: str
    consequence: str


class EnrichItem(BaseModel):
    key: str
    jtbd: str
    kano_prelim: str
    brand_fit: str
    brand_fit_reason: str
    reactions: list[Reaction]


class EnrichOut(BaseModel):
    items: list[EnrichItem]


def enrich_signals(s: Session, project_id: int, run_id: int | None = None) -> int:
    """ДНК бренду з'являється лише тут, коли сигнали й рівні вже зафіксовано."""
    sigs = list(s.scalars(select(SignalRow).where(SignalRow.project_id == project_id)))
    if not sigs:
        return 0
    data = [{"key": x.key, "claim": x.claim, "level": x.level_label, "quotes": [e["quote"] for e in x.evidence[:3]],
             "counter_quotes": [e["quote"] for e in x.counter_evidence[:2]]} for x in sigs]
    system, _ = load_prompt("prioritization", "enrich")
    user = (f"<brand_dna>\n{get_context(s, project_id).brand_dna}\n</brand_dna>\n"
            f"<signals>\n{json.dumps(data, ensure_ascii=False, indent=1)}\n</signals>\nОпиши кожен сигнал за схемою.")
    res = get_gateway().run(task="prioritization.enrich", system=system, user=user, schema=EnrichOut, effort="low",
                            max_tokens=12000, project_id=project_id, run_id=run_id)
    items = {i.key: i for i in res.parsed.items}
    for x in sigs:
        if i := items.get(x.key):
            set_extra(x, jtbd=i.jtbd, kano_prelim=i.kano_prelim if i.kano_prelim in KANO else "unknown",
                      brand_fit={"verdict": i.brand_fit if i.brand_fit in FIT else "unknown", "reason": i.brand_fit_reason},
                      reactions=[r.model_dump() for r in i.reactions[:3]])
    prioritize(sigs)
    update_confidence(s, sigs)
    s.commit()
    return len(items)


def prioritize(sigs: list[SignalRow]) -> None:
    """Порядок показу: обережна (нижня) межа частки, зменшена протидоказами. Не методика, а сортування."""
    lows = [(x.extra or {}).get("share", {}).get("low", 0) for x in sigs]
    mid = median(lows) if lows else 0
    for x, low in zip(sigs, lows):
        against = min(1.0, x.counter_share or 0)
        score = 100 * low * x.level / 4 * (1 - against)
        fit = (x.extra or {}).get("brand_fit", {}).get("verdict", "unknown")
        important = low >= mid and x.level >= 2
        quadrant = "unknown" if fit == "unknown" else ("core" if important else "niche") if fit != "conflict" else ("give_up" if important else "drop")
        set_extra(x, priority=round(score, 1), quadrant=quadrant,
                  priority_formula=f"100 × {low:.2f} (нижня межа частки) × {x.level}/4 (рівень) × {1 - against:.2f} (без протидоказів) = {score:.1f}")


def review_signal(s: Session, project_id: int, signal_id: int, status: str, note: str, title: str | None, claim: str | None,
                  by: str, at: str) -> None:
    x = s.get(SignalRow, signal_id)
    if x is None or x.project_id != project_id:
        raise KeyError(signal_id)
    if status not in ("accepted", "changed", "rejected"):
        raise ValueError("Статус: accepted, changed або rejected")
    if status != "accepted" and len(note.strip()) < 5:
        raise ValueError("Поясніть причину")
    original = (x.review or {}).get("original") or {"title": x.title, "claim": x.claim}
    old = x.claim
    if status == "changed":
        x.title, x.claim = (title or x.title).strip(), (claim or x.claim).strip()
    if x.claim != old:
        follow_claim(s, project_id, old, x.claim)
    x.review = {"status": status, "note": note.strip(), "by": by, "at": at, "original": original}
    s.commit()
    if x.claim != old:
        publish(s, "ClaimReworded", {"project_id": project_id, "old": old, "new": x.claim})


def apply_wave2(s: Session, project_id: int, findings: dict[str, dict]) -> None:
    """findings: ключ сигналу → {n, finding, effect: supports|contradicts|unclear}. Лише для справжніх відповідей."""
    for x in s.scalars(select(SignalRow).where(SignalRow.project_id == project_id)):
        f = findings.get(x.key)
        if not f or (x.extra or {}).get("wave2") == f:
            continue
        set_extra(x, wave2=f)
        if f["effect"] == "contradicts" and words_level(x) > 1:
            set_level(s, x, words_level(x) - 1, f"Друга хвиля (n = {f['n']}) суперечить: {f['finding']}")
        elif f["effect"] == "supports" and words_level(x) == 2 and (x.skeptic or {}).get("verdict") != "fails":
            set_level(s, x, 3, f"Друга хвиля (n = {f['n']}) підтримує: {f['finding']}")
    s.commit()


class HypothesisOut(BaseModel):
    hypothesis_id: str
    status: str  # supported | contradicted | not_enough
    signal_keys: list[str]
    explanation: str


class HypothesesOut(BaseModel):
    checks: list[HypothesisOut]


def with_numbers(talk: str, explanation: str, numbers: dict | None) -> tuple[str, str]:
    """Критерій, записаний до даних, важить більше за враження від розповідей. Розбіжність не ховаємо."""
    verdict = (numbers or {}).get("verdict", "none")
    if verdict == "none":
        return talk, explanation
    if verdict in ("supported", "contradicted"):
        if talk in ("supported", "contradicted") and talk != verdict:
            explanation += " Розповіді кажуть інше, ніж цифри: статус поставлено за критерієм, записаним до збору даних, а розбіжність варто з'ясувати."
        return verdict, explanation
    if verdict == "conflict":
        return "not_enough", explanation + " Виконано умови і підтвердження, і спростування: критерій гіпотези треба уточнити."
    if verdict == "between":
        return "not_enough" if talk == "supported" else talk, explanation + " За цифрами не виконано ні умову підтвердження, ні умову спростування."
    few = any(c.get("small") for c in (numbers or {}).get("checks", []))
    why = "замало відповідей у потрібній групі" if few else "цифри покривають лише частину критерію, решта залежить від розповідей"
    return "not_enough" if talk == "supported" else talk, f"{explanation} За цифрами вердикту немає: {why}."


def compare_hypotheses(s: Session, project_id: int, run_id: int | None = None) -> int:
    """Гіпотези команди з'являються тільки тут, після того як аналіз уже зроблено наосліп."""
    plan = get_plan(s, project_id) or {}
    hyps = plan.get("hypotheses", [])
    sigs = list(s.query(SignalRow).filter(SignalRow.project_id == project_id))
    if not hyps or not sigs:
        return 0
    numbers = check_hypotheses(s, project_id, run_id)
    data = [{"key": x.key, "claim": x.claim, "level": x.level_label, "respondents": x.n_respondents,
             "respondents_against": len({c["respondent"] for c in x.counter_evidence}), "sample": ((x.extra or {}).get("share") or {}).get("n"),
             "quotes": [e["quote"] for e in x.evidence[:4]], "counter_quotes": [c["quote"] for c in x.counter_evidence[:4]],
             "reasons": x.reasons} for x in sigs]
    system, _ = load_prompt("prioritization", "hypotheses")
    user = (f"<signals>\n{json.dumps(data, ensure_ascii=False, indent=1)}\n</signals>\n"
            f"<hypotheses>\n{json.dumps(hyps, ensure_ascii=False, indent=1)}\n</hypotheses>\n"
            "Для кожної гіпотези визнач статус за сигналами і поверни результат за схемою.")
    res = get_gateway().run(task="prioritization.hypotheses", system=system, user=user, schema=HypothesesOut,
                            effort="low", max_tokens=8000, project_id=project_id, run_id=run_id)
    text = {h["id"]: h["text"] for h in hyps}
    levels = {x.key: x.level for x in sigs}
    against = {x.key: x.counter_share for x in sigs}
    for c in res.parsed.checks:
        c.signal_keys = [k for k in c.signal_keys if k in levels]
        # «підтримано» без жодного сигналу другого рівня модель поставити не може
        if c.status == "supported" and not any(levels[k] >= 2 for k in c.signal_keys):
            c.status = "not_enough"
            c.explanation += " Код: жоден із названих сигналів не досягає рівня «сигнал»."
        elif c.status == "supported" and c.signal_keys and all(against.get(k, 0) >= 0.5 for k in c.signal_keys):
            c.status = "contradicted"
            c.explanation += " Код: тих, хто каже протилежне, не менше, ніж прихильників."
        elif c.status == "contradicted" and not c.signal_keys:
            c.status = "not_enough"
        c.status, c.explanation = with_numbers(c.status, c.explanation, numbers.get(c.hypothesis_id))
    s.execute(delete(HypothesisCheckRow).where(HypothesisCheckRow.project_id == project_id))
    s.add_all(HypothesisCheckRow(project_id=project_id, hypothesis_id=c.hypothesis_id, text=text.get(c.hypothesis_id, ""),
                                 status=c.status if c.status in ("supported", "contradicted", "not_enough") else "not_enough",
                                 signal_keys=c.signal_keys, explanation=c.explanation, numbers=numbers.get(c.hypothesis_id))
              for c in res.parsed.checks if c.hypothesis_id in text)
    s.commit()
    return len(res.parsed.checks)
