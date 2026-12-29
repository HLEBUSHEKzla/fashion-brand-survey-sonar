"""Числа бізнес-плану: зберегти, порахувати, помітити, що змінилося."""
import json
from functools import lru_cache

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.finance.domain.inputs import BY_ID, LATER, NUMBERS, PRECISION, described
from app.modules.finance.domain.plan import PERCENTS, lowest_when_slow, solve
from app.modules.finance.infrastructure.models import FinanceModelRow
from app.modules.journey.api import mark_changed, sheet
from app.modules.methods.api import discount_effect, simulate, unit_net
from app.shared.db import SessionLocal
from app.shared.events import subscribe

CHANNEL_NUMBERS = {"share": "частка продажів", "commission": "комісія", "delivery": "доставка", "cod": "післяплата"}


def versions(s: Session, project_id: int) -> list[FinanceModelRow]:
    return list(s.scalars(select(FinanceModelRow).where(FinanceModelRow.project_id == project_id).order_by(FinanceModelRow.version.desc())))


def _open(s: Session, project_id: int) -> FinanceModelRow:
    """Рядок, який можна правити. Закрита версія лишається такою, на якій ухвалили рішення."""
    rows = versions(s, project_id)
    if rows and not rows[0].closed:
        return rows[0]
    row = FinanceModelRow(project_id=project_id, version=rows[0].version + 1 if rows else 1, closed=False,
                          numbers=dict(rows[0].numbers) if rows else {}, channels=list(rows[0].channels) if rows else [])
    s.add(row)
    return row


def _number(raw, title: str, percent: bool = False) -> float | None:
    if raw is None or raw == "":
        return None
    try:
        x = float(str(raw).replace(" ", "").replace("\u00a0", "").replace(",", "."))
    except ValueError:
        raise ValueError(f"«{title}»: тут потрібне число")
    if x < 0 or x != x or x == float("inf"):
        raise ValueError(f"«{title}»: число не може бути від'ємним")
    if percent and x >= 100:
        raise ValueError(f"«{title}»: частка має бути меншою за 100%")
    return x


def save_number(s: Session, project_id: int, key: str, body: dict) -> None:
    if key not in BY_ID and key not in LATER:
        raise KeyError(key)
    n = BY_ID.get(key)
    title, percent = (n.title, n.percent) if n else (LATER[key], key == "discount")
    values = {k: _number(body.get(k), title, percent) for k in ("value", "bad", "good")}
    known = [x for x in values.values() if x is not None]
    if values["value"] is not None and len(known) == 3 and not min(values["bad"], values["good"]) <= values["value"] <= max(values["bad"], values["good"]):
        raise ValueError(f"«{title}»: найімовірніше число має бути між поганим і добрим")
    precision = body.get("precision") or "guess"
    if precision not in PRECISION:
        raise ValueError("Точність: здогад, пропозиція підрядника або факт")
    before = _totals(s, project_id)
    row = _open(s, project_id)
    rest = {k: v for k, v in row.numbers.items() if k != key}
    row.numbers = rest if values["value"] is None else {**rest, key: {**values, "precision": precision, "source": str(body.get("source") or "").strip()[:300]}}
    s.commit()
    _tell(s, project_id, before)


def save_channels(s: Session, project_id: int, rows: list[dict]) -> None:
    clean = []
    for r in rows[:12]:
        name = str(r.get("name") or "").strip()[:60]
        if name:
            clean.append({"name": name, **{k: _number(r.get(k), f"{name}: {t}", k in ("commission",)) or 0 for k, t in CHANNEL_NUMBERS.items()}})
    if len({c["name"].lower() for c in clean}) < len(clean):
        raise ValueError("Два канали з однаковою назвою")
    if sum(c["share"] for c in clean) > 100.01:
        raise ValueError("Частки каналів разом більші за 100%")
    before = _totals(s, project_id)
    _open(s, project_id).channels = clean
    s.commit()
    _tell(s, project_id, before)


def _totals(s: Session, project_id: int) -> dict:
    rows = versions(s, project_id)
    got = solved(rows[0]) if rows else None
    return {"cost": got["cost"], "price": got["price"]} if got else {}


def _tell(s: Session, project_id: int, before: dict) -> None:
    after = _totals(s, project_id)
    for key, name in (("cost", "собівартість"), ("price", "ціна")):
        if key in before and key in after and abs(before[key] - after[key]) >= 0.5:
            mark_changed(s, project_id, key, f"{name} була {before[key]:.0f} грн, стала {after[key]:.0f}")


def values(row: FinanceModelRow) -> dict[str, float] | None:
    """Числа для рахунку: частки замість відсотків, нулі замість того, чого ще не знаємо. None — рахувати зарано."""
    known = {k: v["value"] for k, v in row.numbers.items() if v.get("value") is not None}
    if any(n.needed and n.id not in known for n in NUMBERS):
        return None
    out = {n.id: known.get(n.id, 0.0) / (100 if n.id in PERCENTS else 1) for n in NUMBERS}
    return out if out["price"] > 0 and out["material"] + out["work"] + out["packaging"] > 0 else None


def solved(row: FinanceModelRow, **replace: float) -> dict | None:
    v = values(row)
    if v is None:
        return None
    return solve({**v, **replace}, row.channels, (row.numbers.get("target_markup") or {}).get("value"))


def missing(row: FinanceModelRow) -> list[str]:
    """Що найчастіше забувають. Нуль теж відповідь, якщо поруч записано чому."""
    out = [n.often_forgotten for n in NUMBERS if n.often_forgotten and not (x := row.numbers.get(n.id) or {}).get("value") and not (x.get("value") == 0 and x.get("source"))]
    return out


@lru_cache(maxsize=64)
def _chances(numbers: str, channels: str) -> dict:
    v, spread = json.loads(numbers)
    return simulate({k: tuple(x) for k, x in spread.items()}, lambda draw: lowest_when_slow({**v, **draw}, _parsed(channels)))


@lru_cache(maxsize=64)
def _parsed(channels: str) -> list[dict]:
    return json.loads(channels)


def chances(row: FinanceModelRow, **replace: float) -> dict | None:
    """Тисячі сценаріїв. Беремо лише числа, для яких є три оцінки."""
    v = values(row)
    if v is None:
        return None
    scale = lambda k, x: x / 100 if k in PERCENTS else x  # noqa: E731
    spread = {k: [scale(k, n["bad"]), scale(k, n["value"]), scale(k, n["good"])] for k, n in row.numbers.items()
              if k in BY_ID and all(n.get(x) is not None for x in ("bad", "value", "good")) and k not in replace}
    if not spread:
        return None
    got = _chances(json.dumps([{**v, **replace}, spread], sort_keys=True), json.dumps(row.channels, sort_keys=True))
    return {**got, "numbers": [BY_ID[k].title for k in spread]}


def discount(row: FinanceModelRow) -> dict | None:
    v, d = values(row), (row.numbers.get("discount") or {}).get("value")
    if v is None or not d:
        return None
    got = solved(row)
    channels = row.channels or []
    total = sum(c["share"] for c in channels) or 1
    average = lambda k: sum(c[k] * c["share"] for c in channels) / total if channels else 0.0  # noqa: E731
    share = v["acquiring"] + v["tax"] + v["ads"] + average("commission") / 100
    return {"discount": d / 100, **discount_effect(v["price"], got["cost"], share, d / 100, average("delivery") + average("cod"))}


def wholesale(s: Session, project_id: int, row: FinanceModelRow) -> dict | None:
    """Що лишається з речі, коли партнер забере свою частку. Реклама й банк тут уже його клопіт."""
    v, cut = values(row), sheet(s, project_id, "partner").get("cut")
    if v is None or not cut or cut >= 100:
        return None
    got = solved(row)
    return {"left": unit_net(v["price"] * (1 - cut / 100), tax=v["tax"]) - got["cost"], "half": got["left"] / 2, "cut": cut}


def view(s: Session, project_id: int) -> dict:
    rows = versions(s, project_id)
    row = rows[0] if rows else FinanceModelRow(project_id=project_id, version=1, closed=False, numbers={}, channels=[])
    asked = [n.id for n in NUMBERS]
    return {"version": row.version, "closed": row.closed, "asked": described(), "precision": PRECISION, "numbers": row.numbers, "channels": row.channels,
            "next": next((k for k in asked if k not in row.numbers), None), "filled": sum(k in row.numbers for k in asked), "total": len(asked),
            "lacking": [n.title for n in NUMBERS if n.needed and n.id not in row.numbers], "missing": missing(row), "result": solved(row), "chances": chances(row),
            "discount": discount(row), "wholesale": wholesale(s, project_id, row),
            "history": [{"version": r.version, "at": r.created_at.isoformat(), "cost": round(g["cost"], 2), "price": g["price"]} for r in rows if (g := solved(r))]}


def current(s: Session, project_id: int) -> FinanceModelRow | None:
    return next(iter(versions(s, project_id)), None)


def agreed_plan(s: Session, project_id: int) -> FinanceModelRow | None:
    """Версія, на якій ухвалено рішення про гроші. Немає — беремо теперішню."""
    rows = versions(s, project_id)
    return next((r for r in rows if r.closed), rows[0] if rows else None)


def _on_decision(payload: dict) -> None:
    if payload["slot"] == "money_decision" and payload["outcome"] == "agreed":
        with SessionLocal() as s:
            if (row := current(s, payload["project_id"])) and not row.closed:
                row.closed = True
                s.commit()


subscribe("JourneyDecided", _on_decision)
