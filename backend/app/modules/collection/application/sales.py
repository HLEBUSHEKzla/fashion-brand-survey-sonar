"""Знімок продажів: що розпродано, чи вистачить до нової партії, де помилилися прогнози. Рахунок веде код."""
import csv
import io
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.collection.application.items import items_of
from app.modules.collection.application import trials
from app.modules.collection.application.needs import links_of
from app.modules.collection.domain.cards import read_columns
from app.modules.collection.infrastructure.models import SnapshotRow
from app.modules.finance.api import agreed_plan, solved, values
from app.modules.journey.api import add_forecast, by_slot, forecasts, gather_facts, settle_forecast, sheet, votes
from app.modules.methods.api import FULL_PRICE, abc_classes, own_correction, true_demand, weeks_left
from app.modules.prioritization.api import signals
from app.shared.db import SessionLocal
from app.shared.events import answer, subscribe

MAX_ROWS = 500


def _num(x) -> float | None:
    try:
        v = float(str(x).replace(" ", "").replace("\u00a0", "").replace(",", ".").rstrip("%"))
        return v if v >= 0 and v == v and v != float("inf") else None
    except (TypeError, ValueError):
        return None


def _table(data: bytes, filename: str) -> list[list[str]]:
    if filename.lower().endswith((".xlsx", ".xlsm")):
        from openpyxl import load_workbook
        ws = load_workbook(io.BytesIO(data), read_only=True, data_only=True).worksheets[0]
        return [["" if c is None else str(c) for c in r] for r in ws.iter_rows(values_only=True)]
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = data.decode("cp1251")
    return list(csv.reader(io.StringIO(text), delimiter=";" if text[:2000].count(";") > text[:2000].count(",") else ","))


def _match(name: str, items: list) -> int | None:
    low = name.lower()
    return next((i.id for i in items if i.name.lower() == low), None) or next((i.id for i in sorted(items, key=lambda i: -len(i.name)) if i.name.lower() in low), None)


def import_sales(s: Session, project_id: int, data: bytes, filename: str, day: str = "", season_weeks=None, buyers=None, repeat=None, asked_for: str = "") -> dict:
    table = [r for r in _table(data, filename) if any(c.strip() for c in r)]
    if len(table) < 2:
        raise ValueError("У таблиці немає рядків із продажами")
    cols, personal = read_columns(table[0])
    lack = [n for k, n in (("name", "позиція"), ("sold", "продано"), ("stock", "залишок")) if k not in cols]
    if lack:
        raise ValueError(f"Не бачу стовпчиків: {', '.join(lack)}. Назвіть їх у першому рядку")
    items, rows, bad = items_of(s, project_id, dropped=True), [], 0
    for r in table[1:MAX_ROWS + 1]:
        get = lambda k, row=r: row[cols[k]].strip() if k in cols and cols[k] < len(row) else ""  # noqa: E731
        sold, stock = _num(get("sold")), _num(get("stock"))
        if not get("name") or sold is None or stock is None:
            bad += 1
            continue
        rows.append({"name": get("name")[:120], "item_id": _match(get("name"), items), "sold": sold, "stock": stock, "weeks": _num(get("weeks")), "price": _num(get("price")), "full": _num(get("full"))})
    if not rows:
        raise ValueError("Жодного рядка не вдалося прочитати: перевірте, чи продано й залишок записано числами")
    try:
        day = date.fromisoformat(day).isoformat() if day else date.today().isoformat()
    except ValueError:
        raise ValueError("Дата знімка має бути справжньою датою")
    whole = lambda x: int(v) if (v := _num(x)) is not None else None  # noqa: E731
    if whole(repeat) and whole(buyers) is not None and whole(repeat) > whole(buyers):
        raise ValueError("Повторних покупців не може бути більше, ніж усіх")
    snap = SnapshotRow(project_id=project_id, day=day, season_weeks=_num(season_weeks), buyers=whole(buyers), repeat=whole(repeat), asked_for=asked_for.strip()[:3000], rows=rows)
    s.add(snap)
    s.commit()
    settled = settle(s, project_id)
    return {"rows": len(rows), "skipped": bad, "dropped_columns": personal, "unknown": [r["name"] for r in rows if r["item_id"] is None], "settled": settled}


def snapshots(s: Session, project_id: int) -> list[SnapshotRow]:
    return list(s.scalars(select(SnapshotRow).where(SnapshotRow.project_id == project_id).order_by(SnapshotRow.day.desc(), SnapshotRow.id.desc())))


def latest(s: Session, project_id: int) -> SnapshotRow | None:
    return next(iter(snapshots(s, project_id)), None)


def remove(s: Session, project_id: int, snapshot_id: int) -> None:
    row = s.get(SnapshotRow, snapshot_id)
    if row is None or row.project_id != project_id:
        raise KeyError(snapshot_id)
    s.delete(row)
    s.commit()


def positions(s: Session, project_id: int, wait_weeks: float | None = None) -> list[dict]:
    """Кожна позиція: скільки продано, на скільки вистачить, скільки могли б продати."""
    snap = latest(s, project_id)
    if snap is None:
        return []
    items = {i.id: i for i in items_of(s, project_id, dropped=True)}
    rule = sheet(s, project_id, "weak_rule").get("share")
    classes = abc_classes({r["name"]: r["sold"] * (r["price"] or 0) for r in snap.rows}) or {}
    out = []
    for r in snap.rows:
        i = items.get(r["item_id"])
        all_units = r["sold"] + r["stock"]
        share = r["sold"] / all_units if all_units else None
        gone = r["stock"] == 0 and r["sold"] > 0
        left = weeks_left(r["stock"], r["sold"], r["weeks"]) if r["weeks"] else None
        out.append({**r, "role": i.role if i else None, "after": i.after if i else "", "share": share, "sold_out": gone,
                    "demand": round(true_demand(r["sold"], r["weeks"], snap.season_weeks)) if gone and r["weeks"] and snap.season_weeks and snap.season_weeks > r["weeks"] else None,
                    "weeks_left": left, "short": bool(left is not None and wait_weeks and r["stock"] > 0 and left < wait_weeks), "class": classes.get(r["name"]),
                    "weak": bool(rule and share is not None and 100 * share < rule), "full_share": r["full"] / r["sold"] if r["full"] is not None and r["sold"] else None,
                    "per_week": r["sold"] / r["weeks"] if r["weeks"] else None})
    return out


def sold_of(s: Session, project_id: int, item_id: int) -> str:
    snap = latest(s, project_id)
    rows = [r for r in snap.rows if r["item_id"] == item_id] if snap else []
    return f"Продано {sum(r['sold'] for r in rows):g}, лишилося {sum(r['stock'] for r in rows):g} (на {snap.day})" if rows else ""


def kept_words(s: Session, project_id: int) -> tuple[dict | None, str]:
    """Скільки обіцянок стали покупками. Замало даних — None, числа не сходяться — пояснення замість підрахунку."""
    c = sheet(s, project_id, "own_correction")
    bought, promised = (int(c.get(k) or 0) for k in ("bought", "promised")) if c else (0, 0)
    if bought > promised:
        return None, f"Купили {bought}, а обіцяли {promised}. Рахуємо лише тих, хто обіцяв, тож покупців не може бути більше. Виправте таблицю «Обіцяли й купили»."
    return own_correction(bought, promised), ""


def full_price(snap: SnapshotRow | None) -> dict | None:
    """Частка проданого без знижки. Рахуємо лише речі, де таблиця її називає."""
    rows = [r for r in snap.rows if r["full"] is not None and r["sold"]] if snap else []
    return {"share": sum(r["full"] for r in rows) / sum(r["sold"] for r in rows), "goal": FULL_PRICE, "positions": len(rows)} if rows else None


def view(s: Session, project_id: int) -> dict:
    snap = latest(s, project_id)
    known = gather_facts(s, project_id)
    kept, wrong = kept_words(s, project_id)
    return {"snapshot": {"id": snap.id, "day": snap.day, "season_weeks": snap.season_weeks, "buyers": snap.buyers, "repeat": snap.repeat, "asked_for": snap.asked_for} if snap else None,
            "history": [{"id": x.id, "day": x.day, "positions": len(x.rows), "sold": sum(r["sold"] for r in x.rows)} for x in snapshots(s, project_id)],
            "positions": positions(s, project_id, known.get("production_weeks")), "production_weeks": known.get("production_weeks"), "rule": known.get("weak_rule"), "full_price": full_price(snap), "kept": kept, "kept_wrong": wrong}


HALF = "за сезон продасться щонайменше половина партії"


def forecast_batch(s: Session, project_id: int) -> int:
    """Рішення про партію — це прогноз. Записуємо його до продажів разом із рівнем доказів, на якому він стоїть."""
    ballots, level = votes(s, project_id), {x["claim"]: x["level"] for x in signals(s, project_id)["signals"]}
    links = links_of(s, project_id)
    n = 0
    for i in items_of(s, project_id):
        if i.verdict != "batch":
            continue
        v, d = ballots.get(str(i.id)), trials.demand_result(i)
        said = v["yes"] + v["no"] if v else 0
        # голоси команди з поправкою: одна думка не дає ні певності, ні відчаю
        chance = (v["yes"] + 1) / (said + 2) if said else 0.5
        proven = 4 if d and d["outcome"] == "passed" else max((level.get(x.need, 1) for x in links if x.item_id == i.id), default=1)
        add_forecast(s, project_id, 8, f"«{i.name}»: {HALF}", max(chance, 0.75) if proven == 4 else chance, level=min(3, proven) if proven < 4 else 4, about=f"item:{i.id}")
        n += 1
    return n


MONTH, FROM_WEEKS = 52 / 12, 4  # темп міряємо щонайменше за місяць продажів


def settle_money(s: Session, project_id: int, snap: SnapshotRow) -> int:
    """Прогнози бізнес-плану: скільки штук на місяць і чи досить цього, щоб вийти в нуль."""
    rows, plan = [r for r in snap.rows if r["weeks"]], agreed_plan(s, project_id)
    got = solved(plan) if plan else None
    if got is None or not rows or max(r["weeks"] for r in rows) < FROM_WEEKS:
        return 0
    pace = sum(r["sold"] / r["weeks"] for r in rows) * MONTH
    over = snap.season_weeks and all(r["weeks"] >= snap.season_weeks for r in rows)
    aim, done = {"money:sales": values(plan)["sales"], "money:zero": (got["break_even"] or {}).get("units")}, 0
    for f in forecasts(s, project_id):
        if (want := aim.get(f["about"] or "")) is not None and (pace >= want or over):
            settle_forecast(s, project_id, f["id"], pace >= want, f"Виходить {pace:.0f} шт. на місяць станом на {snap.day}")
            done += 1
    return done


def settle(s: Session, project_id: int) -> int:
    """Звіряє прогнози про речі зі знімком. Поки сезон триває, «не справдилося» не пишемо."""
    snap = latest(s, project_id)
    if snap is None:
        return 0
    done = 0
    for f in forecasts(s, project_id):
        if not (f["about"] or "").startswith("item:"):
            continue
        rows = [r for r in snap.rows if r["item_id"] == int(f["about"][5:])]
        units = sum(r["sold"] + r["stock"] for r in rows)
        if not units:
            continue
        share = sum(r["sold"] for r in rows) / units
        over = snap.season_weeks and all((r["weeks"] or 0) >= snap.season_weeks for r in rows)
        if share >= 0.5 or over:
            settle_forecast(s, project_id, f["id"], share >= 0.5, f"Продано {share:.0%} партії на {snap.day}")
            done += 1
    settle_money(s, project_id, snap)
    return done


def _on_decision(payload: dict) -> None:
    if payload["slot"] == "batch_decision" and payload["outcome"] == "agreed":
        with SessionLocal() as s:
            d = by_slot(s, payload["project_id"], "batch_decision")
            if d and d.option in ("order", "less"):
                forecast_batch(s, payload["project_id"])


subscribe("JourneyDecided", _on_decision)
answer("OwnCorrection", lambda s, payload: kept_words(s, payload["project_id"])[0])
