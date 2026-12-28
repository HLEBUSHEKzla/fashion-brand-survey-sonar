"""Таблиці CSV, які відкриваються в Google Таблицях і Excel."""
import csv
import io

from sqlalchemy.orm import Session

from app.modules.coding.api import codings
from app.modules.orchestration.api import decisions
from app.modules.prioritization.api import signals
from app.modules.quant.api import wave2
from app.modules.strategy.api import alternatives


def _signals(s, pid):
    for x in signals(s, pid)["signals"]:
        sh = x["share"] or {}
        yield {"ключ": x["key"], "сигнал": x["title"], "твердження": x["claim"], "рівень": x["level_label"], "респондентів": x["n_respondents"],
               "частка у вибірці": sh.get("value"), "інтервал від": sh.get("low"), "інтервал до": sh.get("high"),
               "проти, частка": x["counter_share"], "скептик": (x["skeptic"] or {}).get("verdict"), "пріоритет": x["priority"],
               "відповідність ДНК": x["brand_fit"]["verdict"], "рішення людини": x["review"].get("status"),
               "за": " | ".join(f"«{e['quote']}» ({e['fragment']})" for e in x["evidence"][:5]),
               "проти": " | ".join(f"«{e['quote']}» ({e['fragment']})" for e in x["counter_evidence"][:5])}


def _kano(s, pid):
    for k in (wave2(s, pid).get("results") or {}).get("kano", []):
        yield {"ознака": k["feature"], "n": k["n"], "категорія": k["category"], "різниця значуща": k["significant"], "CS+": k["cs_plus"],
               "CS−": k["cs_minus"], **k["counts"]}


def _decisions(s, pid):
    for d in decisions(s, pid):
        yield {"коли": d["at"], "хто": d["user"], "точка": d["gate_title"], "вибір": d["choice"], "причина": d["reason"],
               "думка до підказок": d["own_opinion"], "що показала перевірка": d["outcome"]}


def _codings(s, pid):
    for a in codings(s, pid)["assignments"]:
        yield {"фрагмент": a["fragment"], "респондент": a["respondent"], "код": a["code_id"], "цитата": a["quote"], "позиція": a["stance"],
               "дослівна": a["verbatim"], "кодувальник": a["coder"], "впевненість": a["confidence"], "перевірка людиною": a["review"]}


def _alternatives(s, pid):
    for a in alternatives(s, pid):
        c = (a["business_card"] or {}).get("computed", {})
        yield {"ключ": a["key"], "назва": a["title"], "сегмент": a["segment"], "потреби": "; ".join(a["needs"]), "відмовляється від": a["gives_up"],
               "сигнали": ", ".join(a["signal_keys"]), "ризики": "; ".join(a["risks"]), "контраргументи": "; ".join(a["counter_arguments"]),
               "маржа, %": c.get("margin_pct"), "прибуток на 1000 відвідувачів": c.get("profit_per_1000")}


TABLES = {"signals": _signals, "kano": _kano, "decisions": _decisions, "codings": _codings, "alternatives": _alternatives}


def _safe(v):
    """Клітинка, що починається з =, +, - чи @, у таблиці виконалася б як формула."""
    return "'" + v if isinstance(v, str) and v[:1] in "=+-@\t\r" and v else v


def table_csv(s: Session, project_id: int, name: str) -> bytes:
    rows = list(TABLES[name](s, project_id))
    buf = io.StringIO()
    if rows:
        w = csv.DictWriter(buf, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows({k: _safe(v) for k, v in r.items()} for r in rows)
    return buf.getvalue().encode("utf-8-sig")
