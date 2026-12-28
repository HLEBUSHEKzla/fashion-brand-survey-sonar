"""Тестові дані про вигаданий бренд трикотажу «Вовняр» (backend/seed/knitwear).

Запуск з папки backend:
    python -m app.seed load     # проєкт і все, що команда зазвичай вносить руками
    python -m app.seed reset    # видалити лише цей проєкт

Модель не викликається, бюджет не витрачається. Решта проєктів у базі не змінюється.
"""
import argparse
import json
import sys
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.main import seed_demo_users
from app.models_registry import init_db
from app.modules.competitors.api import add as add_competitor
from app.modules.identity.api import Role, create_user, grant
from app.modules.ideas.api import add as add_idea
from app.modules.ideas.api import update as update_idea
from app.modules.ingestion.api import import_file
from app.modules.knowledge.api import add_document
from app.modules.projects.api import create_project, delete_project, set_brand
from app.modules.projects.infrastructure.models import ProjectRow
from app.modules.survey_plan.api import add_cvi, question_index, save_plan
from app.shared.config import ROOT_DIR, get_settings
from app.shared.db import SessionLocal

SEED_DIR = ROOT_DIR / "backend" / "seed" / "knitwear"
DATA_FILES = (".csv", ".txt", ".docx", ".srt", ".vtt", ".json")


class SeedError(RuntimeError):
    """Зрозуміла причина, чому сідер не може продовжити."""


def _read(name: str) -> str:
    return (SEED_DIR / name).read_text(encoding="utf-8")


def extras() -> dict:
    return json.loads(_read("extras.json"))


def find_project(s: Session) -> ProjectRow | None:
    return s.scalar(select(ProjectRow).where(ProjectRow.name == extras()["project"]))


def team(s: Session) -> list[tuple[int, str, Role]]:
    """Користувачі з demo_users.json. Наявні лишаються без змін, зокрема зі своїми паролями."""
    path = Path(get_settings().seed_file)
    if not path.exists():
        raise SeedError(f"Немає файлу {path}. Скопіюйте demo_users.example.json і задайте паролі.")
    users = json.loads(path.read_text(encoding="utf-8"))["users"]
    return [(create_user(s, u["email"], u["name"], u["password"]).id, u["name"], Role(u["role"])) for u in users]


def load_data(s: Session, people: list[tuple[int, str, Role]]) -> int:
    """Створює проєкт і заповнює екрани, які команда заповнює вручну."""
    ex = extras()
    if find_project(s):
        raise SeedError(f"Проєкт «{ex['project']}» уже є. Щоб почати спочатку, виконайте reset.")
    pid = create_project(s, ex["project"], ex["description"]).id
    for user_id, _, role in people:
        grant(s, user_id, pid, role)
    author = people[0][1]

    set_brand(s, pid, _read("brand_dna.md"), _read("research_goals.md"))
    plan = json.loads(_read("survey_plan.json"))
    save_plan(s, pid, plan, author, "початковий план")
    for expert, ratings in ex["cvi"].items():
        add_cvi(s, pid, expert, ratings)

    questions = question_index(plan)
    files = [SEED_DIR / "forms.csv", *sorted((SEED_DIR / "interviews").iterdir()), *sorted((SEED_DIR / "transcripts").iterdir())]
    for f in files:
        if f.suffix.lower() not in DATA_FILES:
            continue
        r = import_file(s, pid, f.name, f.read_bytes(), questions)
        note = f", відкинуто анкет неповнолітніх: {r['minors_skipped']}" if r["minors_skipped"] else ""
        print(f"  {f.name}: людей {r['respondents']}, фрагментів {r['fragments']}, знеособлень {r['replacements']}{note}")

    for doc in sorted((SEED_DIR / "kb").glob("*.md")):
        add_document(s, pid, doc.stem, doc.read_text(encoding="utf-8"), ex["kb_kinds"].get(doc.stem, "internal"))
    for c in ex["competitors"]:
        add_competitor(s, pid, c["name"], c["tier"], "", c["notes"])
    for i in ex["ideas"]:
        row = add_idea(s, pid, i["title"], i["description"], author)
        patch = {k: i[k] for k in ("status", "test_threshold", "test_result") if k in i}
        if patch:
            update_idea(s, pid, row.id, patch)
    return pid


def reset(s: Session) -> bool:
    p = find_project(s)
    if not p:
        return False
    delete_project(s, p.id)
    return True


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m app.seed", description="Тестові дані про вигаданий бренд трикотажу")
    ap.add_argument("command", choices=("load", "reset"))
    command = ap.parse_args(argv).command
    init_db()
    try:
        with SessionLocal() as s:
            if command == "reset":
                print("Тестовий проєкт видалено." if reset(s) else "Тестового проєкту в базі немає.")
                return 0
            seed_demo_users()
            pid = load_data(s, team(s))
        print(f"Готово: http://127.0.0.1:8000/projects/{pid}")
        return 0
    except SeedError as exc:
        print(exc, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
