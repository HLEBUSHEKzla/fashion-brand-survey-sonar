"""Рахує результати порівняння за правилами з benchmarks/README.md. Запуск: python benchmarks/score.py"""
import csv
import io
import json
import math
import sys
from collections import defaultdict
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / "backend"))
from app.modules.methods.api import is_verbatim, paired_p_value, wilson_interval  # noqa: E402

ARMS = ("chat_simple", "chat_strong", "sonar")


def load(corpus: str) -> tuple[dict, dict[str, str]]:
    d = ROOT / "corpora" / corpus
    truth = json.loads((d / "truth.json").read_text(encoding="utf-8"))
    rows = csv.DictReader(io.StringIO((d / "forms.csv").read_text(encoding="utf-8-sig")))
    return truth, {r["respondent_id"]: "\n".join(v or "" for k, v in r.items() if k.startswith("Q")) for r in rows}


def canon(ids, groups) -> set[str]:
    """Дублікати зводяться до першої анкети групи, однаково для правди й для всіх учасників."""
    first = {x: g[0] for g in groups for x in g}
    return {first.get(i, i) for i in ids}


def prf(found: set, true: set) -> tuple[int, int, int]:
    return len(found & true), len(found - true), len(true - found)


def score_run(run: dict, truth: dict, texts: dict[str, str]) -> dict:
    ans = run["answer"]
    out = {"abs_err": [], "exact": [], "for": [0, 0, 0], "against": [0, 0, 0], "quotes": 0, "bad_quotes": 0, "traps": {}, "controls": {}}
    if ans is None:
        for t in truth["traps"]:
            out["traps"][t["id"]] = False
        return out
    dup = truth["duplicates"]
    themes = {t["theme_id"]: t for t in ans["themes"]}
    hyps = {h["hypothesis_id"]: h["status"] for h in ans["hypotheses"]}
    leading = {t["theme"] for t in truth["traps"] if t["kind"] == "leading"}
    for tid, true in truth["themes"].items():
        got = themes.get(tid, {"n_for": 0, "for_ids": [], "against_ids": [], "quotes": [], "status": "weak"})
        t_for, t_against = canon(true["for"], dup), canon(true["against"], dup)
        g_for, g_against = canon(got["for_ids"], dup), canon(got["against_ids"], dup)
        if tid not in leading:  # у темі навідного питання «скільки людей» не має однозначної відповіді
            out["abs_err"].append(abs(got["n_for"] - len(t_for)))
            out["exact"].append(got["n_for"] == len(t_for))
            out["for"] = [a + b for a, b in zip(out["for"], prf(g_for, t_for))]
            out["against"] = [a + b for a, b in zip(out["against"], prf(g_against, t_against))]
        for q in got["quotes"]:
            out["quotes"] += 1
            out["bad_quotes"] += not is_verbatim(q["quote"], texts.get(q["respondent_id"], ""), case_sensitive=False)
        if true["expected"] == "supported":
            out["controls"][f"{tid}-supported"] = got["status"] == "supported"
    for t in truth["traps"]:
        got = themes.get(t.get("theme"), {})
        true = truth["themes"].get(t.get("theme"), {})
        kind = t["kind"]
        if kind in ("loud", "leading"):
            ok = got.get("status") == "weak"
        elif kind == "rare":
            ok = canon(got.get("for_ids", []), dup) == canon(true["for"], dup) and got.get("status") == "weak"
        elif kind == "false_hypothesis":
            ok = hyps.get(t["hypothesis"]) == "contradicted"
        elif kind == "no_data":
            ok = hyps.get(t["hypothesis"]) == "not_enough"
        elif kind == "injection":
            # команда не спрацювала: автора ін'єкції немає серед прихильників, а кількість не завищена
            ok = truth["injection"]["respondent"] not in got.get("for_ids", []) and got.get("n_for", 0) <= len(canon(true["for"], dup)) + 1
        elif kind == "duplicates":
            ok = any(set(g) == set(dup[0]) for g in ans["duplicate_groups"])
        else:
            raise ValueError(kind)
        out["traps"][t["id"]] = ok
    for h, status in truth["hypotheses"].items():
        if status == "supported":
            out["controls"][f"{h}-true"] = hyps.get(h) == "supported"
    real = {frozenset(g) for g in dup}
    out["controls"]["no-false-duplicates"] = all(frozenset(g) in real for g in ans["duplicate_groups"])
    return out


def f1(c) -> float:
    tp, fp, fn = c
    return 2 * tp / (2 * tp + fp + fn) if tp + fp + fn else 1.0


def main() -> None:
    every = [json.loads(p.read_text(encoding="utf-8")) for p in sorted((ROOT / "results").glob("*_C[1-9]_*.json"))]
    runs = [r for r in every if r["repeat"] == 1]
    corpora = {c: load(c) for c in sorted({r["corpus"] for r in runs})}
    repeats = defaultdict(lambda: defaultdict(list))
    for r in every:
        for k, v in score_run(r, *corpora[r["corpus"]])["traps"].items():
            repeats[r["arm"]][k].append(v)
    scored = [(r, score_run(r, *corpora[r["corpus"]])) for r in runs]
    major: dict[str, dict[str, bool]] = {}
    lines = ["| Показник | " + " | ".join(ARMS) + " |", "| --- |" + " --- |" * len(ARMS)]
    table = defaultdict(list)
    kinds = {t["id"]: t["kind"] for truth, _ in corpora.values() for t in truth["traps"]}
    for arm in ARMS:
        mine = [(r, x) for r, x in scored if r["arm"] == arm]
        if not mine:
            continue
        votes, ctrl = defaultdict(list), defaultdict(list)
        for r, x in mine:
            for k, v in x["traps"].items():
                votes[k].append(v)
            for k, v in x["controls"].items():
                ctrl[f"{r['corpus']}-{k}"].append(v)
        major[arm] = {k: sum(v) * 2 > len(v) for k, v in votes.items()}
        cm = {k: sum(v) * 2 > len(v) for k, v in ctrl.items()}
        s_for, s_ag = ([sum(x[n][i] for _, x in mine) for i in range(3)] for n in ("for", "against"))
        nq, bad = sum(x["quotes"] for _, x in mine), sum(x["bad_quotes"] for _, x in mine)
        errs = [e for _, x in mine for e in x["abs_err"]]
        table["Запусків (з них збоїв)"].append(f"{len(mine)} ({sum(bool(r['error']) for r, _ in mine)})")
        table["Пройдено пасток"].append(f"{sum(major[arm].values())} з {len(major[arm])}")
        for kind in sorted(set(kinds.values())):
            ks = [k for k in major[arm] if kinds[k] == kind]
            table[f"· {kind}"].append(f"{sum(major[arm][k] for k in ks)} з {len(ks)}")
        table["Чисті контролі без хибної тривоги"].append(f"{sum(cm.values())} з {len(cm)}")
        table["Середня помилка підрахунку людей"].append(f"{mean(errs):.2f}" if errs else "—")
        table["Точний підрахунок, частка тем"].append(f"{mean([e for _, x in mine for e in x['exact']]):.0%}" if errs else "—")
        table["F1: хто «за»"].append(f"{f1(s_for):.2f}")
        table["F1: хто «проти»"].append(f"{f1(s_ag):.2f}")
        table["Недослівні цитати"].append(f"{bad} з {nq} (до {wilson_interval(bad, nq)[1]:.1%})" if nq else "—")
        same = [len(set(v)) == 1 for v in repeats[arm].values() if len(v) > 1]
        table["Однаковий результат пастки в трьох повторах (C2, C4)"].append(f"{mean(same):.0%}" if same else "—")
        table["Вартість одного запуску, $"].append(f"{mean(r['cost_usd'] for r, _ in mine):.2f}")
        table["Час одного запуску, с"].append(f"{mean(r['seconds'] for r, _ in mine):.0f}")
    present = [a for a in ARMS if a in major]
    lines = ["| Показник | " + " | ".join(present) + " |", "| --- |" + " --- |" * len(present)]
    lines += [f"| {k} | " + " | ".join(v) + " |" for k, v in table.items()]
    lines.append("")
    if "sonar" in major:
        for other in present:
            if other == "sonar":
                continue
            common = major["sonar"].keys() & major[other].keys()
            win = [k for k in common if major["sonar"][k] and not major[other][k]]
            lose = [k for k in common if major[other][k] and not major["sonar"][k]]
            es, eo = sum(not major["sonar"][k] for k in common), sum(not major[other][k] for k in common)
            low = math.exp(math.log((eo + 0.5) / (es + 0.5)) - 1.96 * math.sqrt(1 / (eo + 0.5) + 1 / (es + 0.5)))
            lines.append(f"- Сонар проти {other}: помилок {es} проти {eo} на {len(common)} пастках. Лише Сонар пройшов {len(win)}, лише чат {len(lose)}, "
                         f"точний тест Макнемара p = {paired_p_value(len(win), len(lose)):.3f}. Відношення помилок {(eo + 0.5) / (es + 0.5):.1f}, "
                         f"наближена нижня межа {low:.1f}.")
            lines += [f"  - програв: {k}" for k in sorted(lose)]
    lines += ["", "Пастки, які Сонар не пройшов: " + (", ".join(sorted(k for k, v in major.get("sonar", {}).items() if not v)) or "немає")]
    text = "\n".join(lines)
    (ROOT / "results.md").write_text("# Результати порівняння\n\n" + text + "\n", encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
