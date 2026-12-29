"""Що гроші повідомляють шляху: числа для вказівок, картина для рішення ②, сторінка книги."""
from sqlalchemy.orm import Session

from app.modules.finance.application.commands import chances, current, discount, missing, real, solved, values, wholesale, with_real
from app.modules.finance.domain.inputs import BY_ID, PRECISION
from app.modules.journey.api import number, sheet, short_list
from app.shared.events import answer


def facts(s: Session, payload: dict) -> dict:
    pid = payload["project_id"]
    row = current(s, pid)
    got = solved(row) if row else None
    if got is None:
        return {"finance_ready": False}
    slow, mark, top = got["scenarios"]["slow"], got["markup"], got["drivers"][0] if got["drivers"] else None
    losing = [c for c in got["channels"] if c["left"] < 0]
    sale, bulk, payout = discount(row), wholesale(s, pid, row), values(row)["payout"]
    return {
        "finance_ready": True, "missing_costs": short_list(missing(row), 4), "price": round(got["price"]),
        "markup": mark["markup"], "markup_target": mark["target"], "price_for_target": round(mark["price_for_target"]), "cost_for_target": round(mark["cost_for_target"]),
        "payback_month": got["scenarios"]["plan"]["payback_month"],
        "slow_deepest": round(slow["lowest"]), "slow_negative_month": slow["negative_month"], "slow_gap": round(max(0, -slow["lowest"])),
        "reserve_share": got["reserve_share"], "reserve_months": got["reserve_months"] if got["reserve_months"] is not None else 12,
        "cost_guess": any((row.numbers.get(k) or {}).get("precision") == "guess" for k in ("material", "work")),
        "payout_over_profit": payout > 0 and payout > got["profit"],
        "driver": BY_ID[top["key"]].title.lower() if top else None, "driver_effect": top["effect"] if top else None,
        "losing_channels": short_list([c["name"] for c in losing]), "losing_left": round(min(c["left"] for c in losing)) if losing else None,
        "discount": sale["discount"] if sale else None, "discount_times": round(sale["times"], 2) if sale and sale["times"] else None,
        "wholesale_left": round(bulk["left"]) if bulk else None, "wholesale_half": round(bulk["half"]) if bulk else None,
    }


def words(got: dict) -> list[tuple[str, str]]:
    """Розрахунок звичайними реченнями: для книги, плану і заперечень."""
    g = lambda x: number(round(x))  # noqa: E731
    slow, zero = got["scenarios"]["slow"], got["break_even"]
    return [
        ("Скільки коштує річ", f"{g(got['cost'])} грн."), ("За скільки продаємо", f"{g(got['price'])} грн" + (f", націнка {number(got['markup']['markup'], '.1f')}." if got["markup"] else ".")),
        ("Що лишається з однієї речі", f"{g(got['left'])} грн після податку, банку, доставки й реклами."),
        ("Скільки треба на старт", f"{g(got['launch'])} грн до перших продажів, а разом із запасом на пів року {g(got['need_with_reserve'])} грн."),
        ("Коли виходимо в нуль", f"Від {zero['units']} речей на місяць." if zero else "За цих чисел нуля не досягти: кожна річ приносить збиток."),
        ("Якщо вдвічі повільніше", f"Найменший залишок {g(slow['lowest'])} грн на {slow['lowest_month']}-й місяць." + (f" Грошей не вистачить уже на {slow['negative_month']}-й." if slow["negative_month"] else " Грошей вистачає.")),
    ]


def texts(s: Session, payload: dict) -> dict:
    row = current(s, payload["project_id"])
    got = (with_real(s, payload["project_id"], row) if payload["step"] > 5 else solved(row)) if row and payload["step"] in (5, 8, 11) else None
    return {"texts": [{"title": "Розрахунок грошей", "text": "\n".join(f"{a}: {b}" for a, b in words(got))}]} if got else {}


def evidence(s: Session, payload: dict) -> dict:
    """Точка рішення ②: за, проти й наскільки числа можуть помилитися."""
    pid = payload["project_id"]
    row = current(s, pid)
    got = solved(row) if row else None
    if payload["decision"] != 2 or got is None:
        return {}
    out = {"for": [], "against": [], "margins": []}
    say = lambda side, title, text: out[side].append({"title": title, "text": text, "source": "розрахунок", "quotes": []})  # noqa: E731
    g = lambda x: number(round(x))  # noqa: E731
    slow, plan, zero = got["scenarios"]["slow"], got["scenarios"]["plan"], got["break_even"]
    say("for" if got["left"] > 0 else "against", "З однієї речі", f"лишається {g(got['left'])} грн." if got["left"] > 0 else f"збиток {g(-got['left'])} грн. Більше продажів лише збільшать його.")
    if zero:
        enough = values(row)["sales"] >= zero["units"]
        say("for" if enough else "against", "Вихід у нуль", f"треба {zero['units']} речей на місяць, у плані {values(row)['sales']:g}.")
    say("against" if slow["negative_month"] else "for", "Якщо вдвічі повільніше", f"бракуватиме {g(-slow['lowest'])} грн, перший мінус на {slow['negative_month']}-й місяць." if slow["negative_month"] else f"грошей вистачає, найменший залишок {g(slow['lowest'])} грн.")
    if plan["payback_month"]:
        say("for", "Вкладене повертається", f"на {plan['payback_month']}-й місяць, якщо все йде за планом.")
    guesses = [BY_ID[k].title.lower() for k, n in row.numbers.items() if n.get("precision") == "guess" and k in BY_ID]
    if guesses:
        say("against", "На здогадах стоять", f"{short_list(guesses, 5)}.")
    if zero and values(row)["sales"]:
        spare = 1 - zero["units"] / values(row)["sales"]
        if spare > 0:
            say("margins", "Запас у продажах", f"Продажі можуть бути на {spare:.0%} меншими за план, і місяць усе ще виходить у нуль.")
    if got["drivers"]:
        d = got["drivers"][0]
        say("margins", "Найчутливіше число", f"{BY_ID[d['key']].title}: помилка на 10% змінює заробіток з речі на {d['effect']:.0%}.")
    if luck := chances(row):
        say("margins", "Тисячі сценаріїв", f"Гроші закінчуються у {luck['out_of_money']:.0%} випадків. Це не точніше за оцінки, з яких пораховано.")
    return out


def from_samples(s: Session, project_id: int) -> str:
    """Одне речення про те, звідки собівартість, коли її вже дали зразки."""
    got = real(s, project_id)
    if not got:
        return ""
    return "Собівартість справжня, зі зразків." if got["items"] == got["of"] else f"Справжню собівартість знаємо для {got['items']} з {got['of']} речей, для решти взято пропозицію виробника."


def pages(s: Session, payload: dict) -> dict:
    row = current(s, payload["project_id"])
    got = with_real(s, payload["project_id"], row) if row else None
    if got is None:
        return {}
    told = {"ground": "calculated", "ground_label": "порахували"}
    numbers = [[BY_ID[k].title, f"{number(n['value'])} {BY_ID[k].unit}", PRECISION[n["precision"]], n.get("source", "")] for k in BY_ID if (n := row.numbers.get(k))]
    out = [{"key": "result", "title": "Що вийшло", **told, "table": {"head": ["Питання", "Відповідь"], "rows": [list(x) for x in words(got)]}, "note": from_samples(s, payload["project_id"])},
           {"key": "numbers", "title": "На яких числах це стоїть", **told, "table": {"head": ["Число", "Скільки", "Точність", "Звідки"], "rows": numbers}, "note": f"Версія {row.version}."}]
    roles = [r for r in sheet(s, payload["project_id"], "roles") if r.get("who")]
    if roles:
        out.append({"key": "roles_table", "title": "Хто за що відповідає", "ground": "we_decided", "ground_label": "ми вирішили", "table": {"head": ["Ділянка", "Хто"], "rows": [[r["area"], r["who"]] for r in roles]}})
    deal = sheet(s, payload["project_id"], "agreements")
    rows = [[t, f"{deal[k]:g}%" if isinstance(deal[k], float) else deal[k]] for k, t in (("stop_limit", "Де зупиняємось"), ("next_batch", "У наступну партію"), ("reserve", "У запас"), ("owners", "Собі"), ("review", "Коли переглядаємо")) if deal.get(k)]
    if rows:
        out.append({"key": "stop", "title": "Домовленості про гроші", "ground": "we_decided", "ground_label": "ми вирішили", "table": {"head": ["Що", "Як"], "rows": rows}})
    return {"money": out}


answer("JourneyFacts", facts)
answer("JourneyTexts", texts)
answer("JourneyEvidence", evidence)
answer("BookPages", pages)


def _needed(s: Session, payload: dict) -> dict:
    """Скільки речей на місяць треба продати, щоб вийти в нуль: з цього видно, чи вистачить вузького кола."""
    row = current(s, payload["project_id"])
    got = solved(row) if row else None
    return {"units": got["break_even"]["units"]} if got and got["break_even"] else {}


answer("SalesNeeded", _needed)
