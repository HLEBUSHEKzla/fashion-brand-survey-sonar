"""Чат без підказок: сирі файли і прохання зробити висновки. Запуск: python benchmarks/run_free.py <папка з даними> --repeat 1

Відповідь пишеться поруч із даними (<папка>/chat_free_<повтор>.md), бо самі дані закриті.
"""
import argparse
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))
os.chdir(ROOT / "backend")

from pydantic import BaseModel, Field  # noqa: E402

import app.models_registry  # noqa: E402, F401
from app.modules.llm.api import get_gateway  # noqa: E402


class Report(BaseModel):
    text: str = Field(description="уся відповідь користувачеві, у Markdown")


def read(f: Path) -> str:
    if f.suffix == ".docx":
        import docx
        return "\n".join(p.text for p in docx.Document(f).paragraphs)
    return f.read_text(encoding="utf-8-sig")


ap = argparse.ArgumentParser()
ap.add_argument("folder", type=Path)
ap.add_argument("--repeat", type=int, default=1)
args = ap.parse_args()
d = args.folder.resolve()
files = [d / "brand_dna.md", d / "research_goals.md", d / "survey_plan.json", d / "forms.csv",
         *sorted((d / "interviews").glob("*.*")), *sorted((d / "transcripts").glob("*.*"))]
prompt = (ROOT / "benchmarks/prompts/chat_free.md").read_text(encoding="utf-8")
user = prompt + "".join(f"\n\n=== {f.name} ===\n{read(f)}" for f in files)
t0 = time.time()
res = get_gateway().run(task="bench.chat_free", system="Ти — Claude, корисний асистент.", user=user, schema=Report,
                        effort="high", max_tokens=30000)
out = d / f"chat_free_{args.repeat}.md"
out.write_text(res.parsed.text, encoding="utf-8")
print(out.name, f"{time.time() - t0:.0f} с", len(res.parsed.text), "знаків")
