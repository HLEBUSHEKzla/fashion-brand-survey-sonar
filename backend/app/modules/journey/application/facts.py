"""Факти для вказівок. Свої рахує journey, решту дають інші модулі через шину: journey не знає, хто саме відповів."""
import re
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.journey.application import answers, sheets
from app.modules.journey.application.decisions import current, lines, slept
from app.modules.journey.application.setup import participants, project_steps
from app.modules.journey.infrastructure.models import ForecastRow
from app.modules.journey.infrastructure.templates import sensitive_day
from app.modules.methods.api import own_correction
from app.modules.projects.api import get_context
from app.shared.events import collect
from app.shared.revision import until_written

NICHE = {"pay": "люди готові платити", "rare": "мало хто це робить", "able": "ми це вміємо"}
PARTNER = {"rivals": "конкуренти поруч", "volume": "обсяг", "terms": "строки"}


def names(xs: list[str], limit: int = 3) -> str | None:
    """Перелік для тексту вказівки: перші три і скільки ще."""
    xs = [x for x in xs if x]
    if not xs:
        return None
    return ", ".join(xs[:limit]) + (f" і ще {len(xs) - limit}" if len(xs) > limit else "")


def _day(text) -> date | None:
    try:
        return date.fromisoformat(str(text)) if text else None
    except ValueError:
        return None


def _numbers(s: Session, project_id: int, question_id: str, viewer_id: int | None = None) -> list[float]:
    """Закрите число видно лише його автору, тож і у вказівку воно потрапляє лише для автора."""
    return [x["value"] for x in answers.values_of(s, project_id, question_id, viewer_id=viewer_id) if isinstance(x["value"], (int, float))]


def _limits_without_rule(limits: list[str], rules: list[dict]) -> list[str]:
    covered = {(r.get("limit") or "").strip().lower() for r in rules if r.get("rule")}
    return [x for x in limits if x.strip().lower() not in covered]


def own(s: Session, project_id: int, viewer_id: int | None = None, draft: dict | None = None) -> dict:
    ctx = get_context(s, project_id)
    dec = {d.slot: d for d in current(s, project_id)}
    agreed = {k: d for k, d in dec.items() if d.outcome == "agreed"}
    sheet = lambda key: sheets.get(s, project_id, key)  # noqa: E731
    people = participants(s, project_id)

    money, payout = _numbers(s, project_id, "q1.m2", viewer_id), _numbers(s, project_id, "q5.2", viewer_id)
    aloud = _numbers(s, project_id, "q1.h2")
    sources = sheet("sources")
    values, touch, voice = [v for v in sheet("values") if v.get("name")], sheet("touch"), sheet("voice")
    limits = lines(agreed["limits"].statement) if "limits" in agreed else []
    bare = _limits_without_rule(limits, touch)
    own_paper, deal = sheet("ownership"), sheet("agreements")
    shares = [float(x) for x in re.findall(r"\d+(?:[.,]\d+)?", str(own_paper.get("shares", "")).replace(",", "."))]
    roles = [r for r in sheet("roles") if r.get("area")]
    load: dict[str, int] = {}
    for r in roles:
        if r.get("who"):
            load[r["who"].strip()] = load.get(r["who"].strip(), 0) + 1
    top = max(load, key=load.get) if load else None
    branches = [b for b in sheet("branches") if b.get("branch")]
    items_from_theme = {b["item"].strip().lower() for b in branches if b.get("item")}
    frame, launch = sheet("frame"), sheet("launch")
    makers = [m for m in sheet("makers") if m.get("name")]
    niche = sheet("niche")
    empty_niche = [NICHE[k] for k in NICHE if not niche.get(k)]
    partner, market, rule = sheet("partner"), sheet("market"), sheet("weak_rule")
    features = [f for f in sheet("features") if f.get("feature")]
    forecasts = list(s.scalars(select(ForecastRow).where(ForecastRow.project_id == project_id)))
    c = sheet("own_correction")
    kept = own_correction(int(c.get("bought", 0)), int(c["promised"])) if c.get("promised") and c.get("bought", 0) <= c["promised"] else None

    sensitive = None
    concept = dec.get("concept")
    said = (draft or {}).get("concept") or (concept.statement if concept and concept.outcome != "later" else "")
    if said:
        low = said.lower()
        sensitive = next((m.group(0) for w in project_steps(s, project_id)[6].sensitive_words if (m := re.search(rf"\b{w}\w*", low))), None)

    points = {t.decision: t.slot for x in project_steps(s, project_id).values() for t in x.topics if t.decision}
    weeks = [m["weeks"] for m in makers if m.get("weeks")]
    batches = [m["min_batch"] for m in makers if m.get("min_batch")]
    return {
        "brand_text_length": len(ctx.brand_dna), "founders": len(people),
        **{f"decided_{k}": k in agreed for k in ("idea", "proposition", "accuracy", "next_items", "open_need", "money_rules", "restock")},
        **{f"decision_{i}": points[i] in agreed for i in points},
        "assumptions": len(lines(dec["audience"].statement)) if "audience" in dec and dec["audience"].outcome != "later" else 0,
        "audience_unknown": any(x["question_id"] == "q1.4" for x in answers.open_questions(s, project_id, viewer_id=viewer_id)),
        "money_month_min": min(money, default=None), "think_aloud_people": max(aloud, default=None),
        "sources_total": len(sources), "sources_strangers": sum(x.get("audience") == "strangers" for x in sources),
        "niche_missing": len(empty_niche), "niche_missing_names": names(empty_niche),
        "forecast_misses": sum(f.came_true is False for f in forecasts if f.step == 2),
        "confirmed_failed": sum(f.came_true is False and (f.level or 0) >= 3 for f in forecasts),
        "own_share": kept["share"] if kept else None, "own_low": kept["low"] if kept else None, "own_high": kept["high"] if kept else None,
        "limits_count": len(limits), "limits_without_rule": len(bare), "limit_example": bare[0] if bare else None,
        "values_count": len(values), "values_with_action": sum(bool(v.get("action")) for v in values),
        "values_without_action": sum(not v.get("action") for v in values), "values_without_action_names": names([v["name"] for v in values if not v.get("action")]),
        "values_unseen": sum(not v.get("touchpoint") for v in values), "values_unseen_names": names([v["name"] for v in values if not v.get("touchpoint")]),
        "tone_set": bool(voice.get("tone")), "crisis_ready": bool(voice.get("crisis")),
        "mark_owner_set": bool(own_paper.get("owner")), "input_discussed": bool(own_paper.get("input")),
        "shares_equal": len(shares) > 1 and len(set(shares)) == 1,
        "stop_limit_set": bool(deal.get("stop_limit")),
        "payout_month_min": min(payout, default=None), "payout_month_max": max(payout, default=None),
        "payout_gap": max(payout) - min(payout) if len(payout) > 1 else None,
        "role_load": load[top] / len(roles) if top else None, "role_top": top,
        "theme_branches": len(branches), "theme_items": len(items_from_theme),
        "concept_slept": slept(agreed.get("concept")), "sensitive_topic": sensitive,
        "launch_sensitive_day": sensitive_day(_day(frame.get("launch_day"))), "start_sensitive_day": sensitive_day(_day(launch.get("launch_day"))),
        "makers": len(makers), "makers_confirmed": sum(bool(m.get("material_ok")) for m in makers),
        "min_batch": min(batches, default=frame.get("min_batch")), "production_weeks": min(weeks, default=frame.get("timing")),
        "ads_started": bool(launch.get("ads")), "batch_ready": bool(launch.get("batch")),
        "batch_confirmed": bool(agreed.get("batch_decision") and agreed["batch_decision"].option in ("order", "less")),
        "shots_without_idea": sum(bool(x.get("shot")) and not x.get("idea") for x in sheet("shots")),
        "features_untold": sum(not f.get("told") for f in features), "features_untold_names": names([f["feature"] for f in features if not f.get("told")]),
        "weak_rule": rule.get("words") or (f"менше {rule['share']:g}% за сезон" if rule.get("share") else None),
        "partner_started": bool(partner), "partner_missing": names([v for k, v in PARTNER.items() if not partner.get(k)]),
        "new_market": market.get("what"), "new_market_people": int(market.get("people", 0)) if market else None,
    }


def gather(s: Session, project_id: int, viewer_id: int | None = None, draft: dict | None = None) -> dict:
    """draft — текст, який саме зараз хочуть ухвалити: {ділянка: формулювання}. Так видно, чи нове рішення знімає вказівку."""
    return _gather(s, project_id, viewer_id, draft) if draft else _gathered(s, project_id, viewer_id)


@until_written
def _gathered(s: Session, project_id: int, viewer_id: int | None) -> dict:
    return _gather(s, project_id, viewer_id, None)


def _gather(s: Session, project_id: int, viewer_id: int | None, draft: dict | None) -> dict:
    out = own(s, project_id, viewer_id, draft)
    for part in collect(s, "JourneyFacts", {"project_id": project_id, "known": out, "viewer_id": viewer_id}):
        out.update(part)
    return out


def texts(s: Session, project_id: int, step: int) -> list[dict]:
    """Матеріали інших модулів для кроку: висновки людей, картки речей, назви. [{"title", "text"}]"""
    return [x for part in collect(s, "JourneyTexts", {"project_id": project_id, "step": step}) for x in part.get("texts", []) if x.get("text")]


def evidence(s: Session, project_id: int, decision: int) -> dict:
    """Картина «за» і «проти» для точки рішення."""
    out = {"for": [], "against": [], "margins": []}
    for part in collect(s, "JourneyEvidence", {"project_id": project_id, "decision": decision}):
        for k in out:
            out[k] += part.get(k, [])
    return out
