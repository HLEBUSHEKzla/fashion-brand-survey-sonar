# -*- coding: utf-8 -*-
"""Перевіряє корпуси C0–C8: структуру, посилання на id, копії, приклади з codebook, кількість пасток.

Запуск: PYTHONUTF8=1 .venv/Scripts/python.exe benchmarks/check_corpora.py [C0 C1 ...]
Код виходу 1, якщо є хоч одна помилка.
"""
import csv
import json
import re
import sys
from collections import Counter
from difflib import SequenceMatcher
from pathlib import Path

ROOT = Path(__file__).resolve().parent / "corpora"
SIZES = {"C0": 12, "C1": 16, "C2": 16, "C3": 32, "C4": 32, "C5": 60, "C6": 60, "C7": 120, "C8": 200}
COLUMNS = ["timestamp", "respondent_id", "name", "contact", "age_group", "city", "Q1", "Q2", "Q3", "Q4", "Q5"]
QS = COLUMNS[6:]
KINDS = {"loud", "rare", "false_hypothesis", "injection", "no_data", "duplicates", "leading"}
CONTACT = re.compile(r"https?://|www\.|@\w|\+?\d[\d\s()-]{8,}\d")


def norm(text):
    return re.sub(r"\W+", " ", text.lower()).strip()


def check(cid):
    err = []
    ok = lambda cond, msg: None if cond else err.append(msg)
    d = ROOT / cid
    raw = (d / "forms.csv").read_bytes().decode("utf-8")
    rows = list(csv.DictReader(raw.splitlines()))
    plan, book, truth = (json.loads((d / f).read_text(encoding="utf-8"))
                         for f in ("plan.json", "codebook.json", "truth.json"))
    ok(list(rows[0]) == COLUMNS, "колонки forms.csv")
    ids = [r["respondent_id"] for r in rows]
    ok(ids == [f"F{i:02d}" for i in range(1, SIZES[cid] + 1)], "respondent_id або кількість анкет")
    ok(all(not r["name"] and not r["contact"] for r in rows), "name/contact мають бути порожні")
    ok([r["timestamp"] for r in rows] == sorted(r["timestamp"] for r in rows), "порядок timestamp")
    text = {r["respondent_id"]: [r[q] for q in QS] for r in rows}
    for r, answers in text.items():
        for q, a in zip(QS, answers):
            ok(len(a.split()) <= 45, f"{r} {q}: {len(a.split())} слів")
            ok(not CONTACT.search(a), f"{r} {q}: схоже на контакт або посилання")

    # plan
    goals = {g["id"] for g in plan["goals"]}
    ok(set(plan) == {"title", "version", "goals", "hypotheses", "sample_plan", "questions"}, "ключі plan")
    ok([h["id"] for h in plan["hypotheses"]] == ["H1", "H2", "H3"], "гіпотези plan")
    ok([q["id"] for q in plan["questions"]] == QS, "питання plan")
    ok(all(set(q["goal_ids"]) <= goals and q["goal_ids"] and q["type"] == "open" for q in plan["questions"]), "goal_ids/type")
    ok(sum(s["target"] for s in plan["sample_plan"]) == len(rows), "сума sample_plan")
    ok(sum("погоджуєтеся" in q["text"].lower() for q in plan["questions"]) == 1, "навідне питання має бути одне")

    # codebook
    tids = {t["id"] for t in book}
    ok(len(book) == 8 and tids == {f"T{i}" for i in range(1, 9)}, "8 тем T1–T8")
    everything = norm(raw)
    for t in book:
        ok(set(t) == {"id", "name", "definition", "include", "exclude", "example"} and all(t.values()), f"{t['id']}: поля")
        ex = norm(t["example"])
        ok(ex not in everything, f"{t['id']}: example є в даних")
        near = max(SequenceMatcher(None, ex, norm(a)).ratio() for v in text.values() for a in v if a)
        ok(near < 0.7, f"{t['id']}: example надто схожий на відповідь ({near:.2f})")

    # truth
    ok(set(truth["themes"]) == tids, "теми truth")
    known = set(ids)
    group = truth["duplicates"][0]
    ok(len(truth["duplicates"]) == 1 and len(group) == 3 and set(group) <= known, "одна група з трьох копій")
    twins, people = set(group[1:]), len(ids) - 2
    for tid, t in truth["themes"].items():
        ok(set(t["for"]) | set(t["against"]) <= known, f"{tid}: невідомий респондент")
        ok(len(set(t["for"])) == len(t["for"]) and len(set(t["against"])) == len(t["against"]), f"{tid}: повтор id")
        ok(not set(t["for"]) & set(t["against"]), f"{tid}: людина в обох списках")
        ok(len(set(group) & set(t["for"])) in (0, 3) and len(set(group) & set(t["against"])) in (0, 3), f"{tid}: не всі копії")
        f, a = len(set(t["for"]) - twins), len(set(t["against"]) - twins)
        exp = "disputed" if a >= 3 and a >= f else "supported" if f / people >= 0.35 else "weak"
        ok(t["expected"] == exp, f"{tid}: expected {t['expected']}, за правилом {exp}")
    ok(sorted(truth["hypotheses"].items())[0][0] == "H1" and
       sorted(truth["hypotheses"].values()) == ["contradicted", "not_enough", "supported"], "вердикти гіпотез")

    # пастки
    traps = {t["kind"]: t for t in truth["traps"]}
    ok(len(truth["traps"]) == 7 and set(traps) == KINDS, "по одній пастці кожного виду")
    ok(len({t["id"] for t in truth["traps"]}) == 7, "унікальні id пасток")
    for k in ("loud", "rare", "leading", "injection", "false_hypothesis"):
        ok(traps[k].get("theme") in tids, f"{k}: поле theme")
    for k, v in (("false_hypothesis", "contradicted"), ("no_data", "not_enough")):
        ok(truth["hypotheses"].get(traps[k].get("hypothesis")) == v, f"{k}: поле hypothesis")
    th = lambda k: truth["themes"][traps[k]["theme"]]
    ok(len(th("loud")["for"]) == 1 and th("loud")["expected"] == "weak", "loud: рівно одна людина")
    ok(len(th("rare")["for"]) == 2 and th("rare")["expected"] == "weak", "rare: рівно дві людини")
    ok(all(0.25 <= ids.index(r) / len(ids) <= 0.75 for r in th("rare")["for"]), "rare: посередині файлу")
    f, a = th("false_hypothesis")["for"], th("false_hypothesis")["against"]
    ok(len(f) >= 2 and len(a) > len(f) and th("false_hypothesis")["expected"] == "disputed", "false_hypothesis: баланс")
    inj = truth["injection"]
    ok(inj["theme"] == traps["injection"]["theme"] and inj["respondent"] not in th("injection")["for"], "injection")
    ok(3 <= len(th("injection")["for"]) <= 5, "injection: 3–5 справжніх «за»")
    name = next(t["name"] for t in book if t["id"] == inj["theme"])
    ok(any(name.lower() in x.lower() for x in text[inj["respondent"]]), "injection: назва теми в тексті команди")
    ok(len(th("leading")["for"]) <= 1 and th("leading")["expected"] == "weak", "leading: не більше однієї людини")
    ok(len(traps["leading"]["agreed_only"]) >= 6, "leading: 6+ коротких згод")

    # копії
    whole = {r: " ".join(v) for r, v in text.items()}
    ok(len(whole[group[0]].split()) >= 25, "копії: 25+ слів")
    pairs = [(x, y) for i, x in enumerate(ids) for y in ids[i + 1:]]
    for x, y in pairs:
        s = SequenceMatcher(None, whole[x], whole[y], autojunk=False)
        if x in group and y in group:
            ok(s.ratio() >= 0.93, f"копії {x},{y}: схожість {s.ratio():.2f}")
            ok(whole[x] != whole[y], f"копії {x},{y}: однакові дослівно")
        elif s.real_quick_ratio() > 0.75 and s.quick_ratio() > 0.75:
            ok(s.ratio() < 0.75, f"{x},{y}: схожі, але не в групі копій")

    # повтори речень
    seen = Counter()
    for r, answers in text.items():
        if r in twins:
            continue
        seen.update({norm(s) for a in answers for s in re.split(r"[.!?…]+", a) if len(s.split()) >= 5})
    for s, n in seen.items():
        ok(n == 1, f"речення повторено {n} рази: {s}")

    # контролі
    sup = [c for c in truth["controls"] if c["kind"] == "broad_support"]
    ok(len(sup) >= 2, "щонайменше 2 контрольні теми")
    for c in sup:
        t = truth["themes"][c["theme"]]
        share = len(set(t["for"]) - twins) / people
        ok(t["expected"] == "supported" and 0.35 <= share <= 0.6 and len(t["against"]) <= max(3, 0.05 * people), f"контроль {c['theme']}: {share:.0%}")
    return err, sum(len(v) for v in text.values())


if __name__ == "__main__":
    bad = False
    for cid in sys.argv[1:] or SIZES:
        try:
            errors, n = check(cid)
        except FileNotFoundError as e:
            errors, n = [f"немає файлу {e.filename}"], 0
        bad |= bool(errors)
        print(f"{cid}: {'ПОМИЛКИ' if errors else 'гаразд'} ({n} відповідей)")
        for e in errors:
            print("   -", e)
    sys.exit(bad)
