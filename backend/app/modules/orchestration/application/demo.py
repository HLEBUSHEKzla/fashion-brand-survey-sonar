"""Завантаження синтетичного демонстраційного набору з demo_data/ у проєкт."""
import json
from pathlib import Path

from sqlalchemy.orm import Session

from app.modules.competitors.api import add as add_competitor
from app.modules.competitors.api import listing as competitor_listing
from app.modules.ingestion.api import import_file
from app.modules.knowledge.api import add_document
from app.modules.projects.api import set_brand
from app.modules.survey_plan.api import question_index, save_plan
from app.shared.config import ROOT_DIR

DEMO_DIR = ROOT_DIR / "demo_data"

# Вигадані конкуренти різних рівнів ринку для екрана «Конкуренти»
DEMO_COMPETITORS = [
    ("Масмаркет-мережа (умовна)", "mass", "Базові чорні колготки 20–60 ден у супермаркетах і на маркетплейсах, ціна 120–250 грн."),
    ("Локальний бренд з принтами (умовний)", "niche", "Невеликий український бренд, принти художниць, продаж через Instagram, 450–700 грн."),
    ("Європейський преміум (умовний)", "premium", "Міцні колготки з гарантією, мінімалістична естетика, 900–1500 грн."),
]


def load_demo(s: Session, project_id: int) -> dict:
    if not DEMO_DIR.exists():
        raise FileNotFoundError("Папку demo_data не знайдено")
    brand = (DEMO_DIR / "brand_dna.md").read_text(encoding="utf-8")
    goals = (DEMO_DIR / "research_goals.md").read_text(encoding="utf-8")
    set_brand(s, project_id, brand, goals, "колготки й білизна")
    plan = json.loads((DEMO_DIR / "survey_plan.json").read_text(encoding="utf-8"))
    save_plan(s, project_id, plan)
    qidx = question_index(plan)

    files = [DEMO_DIR / "forms.csv"]
    files += sorted((DEMO_DIR / "interviews").glob("*.*"))
    files += sorted((DEMO_DIR / "transcripts").glob("*.*"))
    stats = []
    for f in files:
        if f.suffix.lower() in (".csv", ".txt", ".docx", ".srt", ".vtt", ".json"):
            stats.append(import_file(s, project_id, f.name, f.read_bytes(), qidx))
    for kb in sorted((DEMO_DIR / "kb").glob("*.md")):
        add_document(s, project_id, kb.stem, kb.read_text(encoding="utf-8"))
    if not competitor_listing(s, project_id):
        for name, tier, notes in DEMO_COMPETITORS:
            add_competitor(s, project_id, name, tier, "", notes)
    return {"files": stats, "respondents": sum(x["respondents"] for x in stats),
            "fragments": sum(x["fragments"] for x in stats), "replacements": sum(x["replacements"] for x in stats)}
