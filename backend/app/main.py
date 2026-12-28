"""Точка збирання застосунку: підключення роутерів модулів, CORS, статика фронтенду, демо-користувачі."""
import json
import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import select

from app.modules.analysis.http.router import router as analysis_router
from app.modules.coding.http.router import router as coding_router
from app.modules.competitors.http.router import router as competitors_router
from app.modules.identity.api import Role, create_user, grant
from app.modules.identity.http.router import router as auth_router
from app.modules.ideas.http.router import router as ideas_router
from app.modules.ingestion.http.router import router as ingestion_router
from app.modules.knowledge.http.router import router as knowledge_router
from app.modules.llm.http.router import router as llm_router
from app.modules.orchestration.http.router import router as orchestration_router
from app.modules.prioritization.http.router import router as prioritization_router
from app.modules.projects.api import create_project
from app.modules.projects.http.router import router as projects_router
from app.modules.projects.infrastructure.models import ProjectRow
from app.modules.quant.http.router import router as quant_router
from app.modules.reporting.http.router import router as reporting_router
from app.modules.research.http.router import router as research_router
from app.modules.search.http.router import router as search_router
from app.modules.strategy.http.router import router as strategy_router
from app.modules.survey_plan.http.router import router as plan_router
from app.shared.config import ROOT_DIR, get_settings
from app.models_registry import init_db
from app.shared.db import SessionLocal

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("sonar")


def seed_demo_users() -> None:
    """Демо-користувачі з backend/seed/demo_users.json (файл не комітиться). Паролі в лог не пишуться."""
    path = Path(get_settings().seed_file)
    if not path.exists():
        return
    data = json.loads(path.read_text(encoding="utf-8"))
    with SessionLocal() as s:
        project = s.scalar(select(ProjectRow).where(ProjectRow.name == data["project"]))
        if not project:
            project = create_project(s, data["project"], "Синтетичний демонстраційний набір")
        for u in data["users"]:
            user = create_user(s, u["email"], u["name"], u["password"])
            grant(s, user.id, project.id, Role(u["role"]))
    log.info("Демо-користувачі готові: %d", len(data["users"]))


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    seed_demo_users()
    yield


app = FastAPI(title="Сонар", version="0.1.0", lifespan=lifespan,
              description="Аналіз досліджень аудиторії бренду з рівнями доказовості і рішеннями людини.")
app.add_middleware(CORSMiddleware, allow_origins=get_settings().cors_origins.split(","), allow_credentials=True,
                   allow_methods=["*"], allow_headers=["*"])

for r in (auth_router, projects_router, plan_router, ingestion_router, coding_router, analysis_router,
          prioritization_router, strategy_router, quant_router, search_router, knowledge_router, ideas_router,
          competitors_router, research_router, orchestration_router, reporting_router, llm_router):
    app.include_router(r)


@app.get("/health")
def health():
    return {"status": "ok"}


# Зібраний фронтенд роздається тим самим сервером
DIST = ROOT_DIR / "frontend" / "dist"
if DIST.exists():
    app.mount("/assets", StaticFiles(directory=DIST / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str):
        f = DIST / path
        return FileResponse(f if path and f.is_file() else DIST / "index.html")
