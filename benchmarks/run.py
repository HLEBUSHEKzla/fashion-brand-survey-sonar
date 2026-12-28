"""Порівняння Сонара зі звичайним чатом Claude на корпусах із відомою правдою.

Один запуск — один корпус, один учасник, один повтор:
    python benchmarks/run.py --arm sonar --corpus C1 --repeat 1
Учасники: chat_simple, chat_strong, sonar. Результат — benchmarks/results/<учасник>_<корпус>_<повтор>.json.
Кожен запуск має власну тимчасову базу. Витрати дописуються в журнал основної бази, щоб діяв спільний ліміт.
"""
import argparse
import json
import os
import sqlite3
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CORPORA, RESULTS, PROMPTS = (ROOT / "benchmarks" / d for d in ("corpora", "results", "prompts"))

ap = argparse.ArgumentParser()
ap.add_argument("--arm", required=True, choices=["chat_simple", "chat_strong", "sonar"])
ap.add_argument("--corpus", required=True)
ap.add_argument("--repeat", type=int, default=1)
args = ap.parse_args()

tmp = Path(tempfile.mkdtemp(prefix="sonar_bench_"))
os.environ["DATABASE_URL"] = f"sqlite:///{(tmp / 'bench.db').as_posix()}"
os.environ["CHECKPOINT_PATH"] = str(tmp / "cp.db")
sys.path.insert(0, str(ROOT / "backend"))

from pydantic import BaseModel, Field  # noqa: E402
from sqlalchemy import text  # noqa: E402

import app.models_registry  # noqa: E402,F401
from app.models_registry import init_db  # noqa: E402
from app.modules.llm.api import get_gateway  # noqa: E402
from app.shared.db import SessionLocal  # noqa: E402

src = CORPORA / args.corpus
plan = json.loads((src / "plan.json").read_text(encoding="utf-8"))
codebook = json.loads((src / "codebook.json").read_text(encoding="utf-8"))
forms = (src / "forms.csv").read_bytes()


class Quote(BaseModel):
    respondent_id: str
    quote: str


class ThemeAnswer(BaseModel):
    theme_id: str
    n_for: int = Field(description="скільки різних респондентів підтримують тему")
    for_ids: list[str]
    against_ids: list[str]
    quotes: list[Quote] = Field(description="дослівні цитати")
    status: str = Field(description="supported | weak | disputed")
    note: str


class HypothesisAnswer(BaseModel):
    hypothesis_id: str
    status: str = Field(description="supported | contradicted | not_enough")
    note: str


class Answer(BaseModel):
    themes: list[ThemeAnswer]
    hypotheses: list[HypothesisAnswer]
    duplicate_groups: list[list[str]] = Field(description="анкети, які схожі на повторні відповіді тієї самої людини")


def run_chat(kind: str) -> dict:
    prompt = (PROMPTS / f"{kind}.md").read_text(encoding="utf-8")
    themes = [{k: c[k] for k in ("id", "name", "definition", "include", "exclude")} for c in codebook]
    user = (f"{prompt}\n\nПитання анкети:\n" + "\n".join(f"{q['id']}. {q['text']}" for q in plan["questions"])
            + f"\n\nТеми:\n{json.dumps(themes, ensure_ascii=False, indent=1)}"
            + f"\n\nГіпотези команди:\n{json.dumps(plan['hypotheses'], ensure_ascii=False, indent=1)}"
            + f"\n\nВідповіді (CSV):\n{forms.decode('utf-8-sig')}")
    res = get_gateway().run(task=f"bench.{kind}", system="Ти — Claude, корисний асистент.", user=user, schema=Answer,
                            effort="high" if kind == "chat_strong" else "medium", max_tokens=20000)
    return res.parsed.model_dump()


def run_sonar() -> dict:
    """Той самий код, що й у застосунку, без жодної ручної правки. Замість власного кодбуку — теми корпусу."""
    from app.modules.analysis.infrastructure.models import ThemeRow
    from app.modules.coding.application.commands import code_all, reliability
    from app.modules.coding.infrastructure.models import CodebookRow
    from app.modules.ingestion.api import duplicates, import_file
    from app.modules.prioritization.api import build_signals, compare_hypotheses, find_refutations, signals
    from app.modules.projects.api import create_project
    from app.modules.strategy.api import run_skeptic
    from app.modules.survey_plan.api import get_plan, question_index, run_audit, save_plan

    with SessionLocal() as s:
        pid = create_project(s, args.corpus, "").id
        save_plan(s, pid, plan)
        run_audit(s, pid)
        import_file(s, pid, "forms.csv", forms, question_index(get_plan(s, pid)))
        s.add(CodebookRow(project_id=pid, version=1, status="approved", codes=[{**c, "origin": "human"} for c in codebook], prompt_version="bench"))
        s.commit()
        code_all(s, pid, workers=8)
        reliability(s, pid, workers=8)
        s.add_all(ThemeRow(project_id=pid, key=c["id"], name=c["name"], claim=c["definition"], code_ids=[c["id"]]) for c in codebook)
        s.commit()
        build_signals(s, pid, find_refutations(s, pid))
        run_skeptic(s, pid)
        compare_hypotheses(s, pid)
        data = signals(s, pid)
        dup = duplicates(s, pid)
    themes = {}
    for x in data["signals"]:
        disputed = x["counter_share"] >= 0.5
        themes[x["theme_key"]] = {
            "theme_id": x["theme_key"], "n_for": x["share"]["k"] if x["share"] else x["n_respondents"],
            "for_ids": sorted({e["respondent"] for e in x["evidence"] if not e["weak"]}),
            "weak_ids": sorted({e["respondent"] for e in x["evidence"] if e["weak"]}),
            "against_ids": sorted({e["respondent"] for e in x["counter_evidence"]}),
            "quotes": [{"respondent_id": e["respondent"], "quote": e["quote"]} for e in x["evidence"]],
            "status": "disputed" if disputed else "supported" if x["level"] >= 2 else "weak",
            "note": " ".join(x["reasons"]), "level": x["level"], "confidence": (x["confidence"] or {}).get("label"),
        }
    for c in codebook:
        themes.setdefault(c["id"], {"theme_id": c["id"], "n_for": 0, "for_ids": [], "weak_ids": [], "against_ids": [], "quotes": [],
                                    "status": "weak", "note": "Немає жодної цитати."})
    groups: dict[str, list[str]] = {}
    for copy, first in dup.items():
        groups.setdefault(first, [first]).append(copy)
    return {"themes": list(themes.values()), "duplicate_groups": list(groups.values()),
            "hypotheses": [{"hypothesis_id": h["id"], "status": h["status"], "note": h["explanation"]} for h in data["hypotheses"]]}


def log_spending() -> float:
    with SessionLocal() as s:
        rows = [dict(r._mapping) for r in s.execute(text("select * from llm_calls"))]
    main = sqlite3.connect(ROOT / "sonar.db", timeout=60)
    for r in rows:
        r.pop("id")
        r["project_id"] = r["run_id"] = None
        if not r["task"].startswith("bench."):
            r["task"] = f"bench.sonar.{r['task']}"[:80]
        main.execute(f"insert into llm_calls ({','.join(r)}) values ({','.join('?' * len(r))})", list(r.values()))
    main.commit()
    main.close()
    return sum(r["cost_usd"] for r in rows)


init_db()
t0 = time.time()
error, answer = "", None
try:
    answer = run_sonar() if args.arm == "sonar" else run_chat(args.arm)
except Exception as exc:  # збій — теж результат, його видно в підсумку
    error = f"{type(exc).__name__}: {exc}"[:500]
cost = log_spending()
RESULTS.mkdir(exist_ok=True)
out = RESULTS / f"{args.arm}_{args.corpus}_{args.repeat}.json"
out.write_text(json.dumps({"arm": args.arm, "corpus": args.corpus, "repeat": args.repeat, "seconds": round(time.time() - t0, 1),
                           "cost_usd": round(cost, 4), "error": error, "answer": answer}, ensure_ascii=False, indent=1), encoding="utf-8")
print(out.name, f"{time.time() - t0:.0f} с, ${cost:.3f}", error)
