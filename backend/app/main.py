"""Точка збирання застосунку: підключення роутерів модулів, CORS, статика фронтенду, демо-користувачі."""
import json
import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from sqlalchemy import select

from app.modules.analysis.http.router import router as analysis_router
from app.modules.brandbook import api as _brandbook_api  # noqa: F401
from app.modules.brandbook.http.router import router as brandbook_router
from app.modules.coding.http.router import router as coding_router
from app.modules.collection import api as _collection_api  # noqa: F401
from app.modules.collection.http.router import router as collection_router
from app.modules.competitors.http.router import router as competitors_router
from app.modules.finance import api as _finance_api  # noqa: F401
from app.modules.finance.http.router import router as finance_router
from app.modules.identity.api import Role, create_user, grant, has_users
from app.modules.identity.http.router import members_router, router as auth_router
from app.modules.ideas.http.router import router as ideas_router
from app.modules.ingestion.http.router import router as ingestion_router
from app.modules.journey.http.router import router as journey_router
from app.modules.knowledge.http.router import router as knowledge_router
from app.modules.llm.api import BudgetExceeded, LLMOutputError, LLMUnavailable
from app.modules.llm.http.router import router as llm_router
from app.modules.methods.http.router import router as methods_router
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
from app.shared.ratelimit import rate_limit

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("sonar")


def seed_demo_users() -> None:
    """Демо-користувачі з backend/seed/demo_users.json (файл не комітиться). Паролі в лог не пишуться."""
    path = Path(get_settings().seed_file)
    if not path.exists():
        return
    data = json.loads(path.read_text(encoding="utf-8"))
    with SessionLocal() as s:
        if has_users(s):
            return  # лише перший запуск: інакше видалений демо-проєкт і змінені ролі поверталися б після кожного перезапуску
        project = s.scalar(select(ProjectRow).where(ProjectRow.name == data["project"]))
        if not project:
            project = create_project(s, data["project"], "Синтетичний демонстраційний набір")
        for u in data["users"]:
            user = create_user(s, u["email"], u["name"], u["password"])
            grant(s, user.id, project.id, Role(u["role"]))
    log.info("Демо-користувачі готові: %d", len(data["users"]))


@asynccontextmanager
async def lifespan(app: FastAPI):
    st = get_settings()
    if st.jwt_secret == "change-me" and not st.database_url.startswith("sqlite"):
        raise RuntimeError("Задайте JWT_SECRET: зі стандартним значенням токени може підробити будь-хто")
    init_db()
    seed_demo_users()
    yield


app = FastAPI(title="Сонар", version="0.1.0", lifespan=lifespan,
              description="Аналіз досліджень аудиторії бренду з рівнями доказовості і рішеннями людини.")
app.add_middleware(CORSMiddleware, allow_origins=get_settings().cors_origins.split(","), allow_credentials=True,
                   allow_methods=["*"], allow_headers=["*"])

app.middleware("http")(rate_limit)


# Однакові відповіді на помилки моделі для всіх модулів
@app.exception_handler(BudgetExceeded)
async def on_budget(_, exc):
    return JSONResponse({"detail": str(exc)}, status_code=402)


@app.exception_handler(LLMOutputError)
@app.exception_handler(LLMUnavailable)
async def on_model_error(_, exc):
    log.warning("Модель: %s", exc)
    return JSONResponse({"detail": f"Модель не відповіла як слід, спробуйте ще раз. {exc}"}, status_code=502)


for r in (auth_router, projects_router, plan_router, ingestion_router, coding_router, analysis_router,
          prioritization_router, strategy_router, quant_router, search_router, knowledge_router, ideas_router,
          competitors_router, research_router, orchestration_router, reporting_router, llm_router,
          methods_router, members_router, journey_router, brandbook_router, finance_router, collection_router):
    app.include_router(r)


@app.get("/health")
def health():
    return {"status": "ok"}


# Зібраний фронтенд роздається тим самим сервером
DIST = ROOT_DIR / "frontend" / "dist"


def safe_static(root: Path, path: str) -> Path | None:
    """Файл усередині root або None. Шлях із «..» не може вивести за межі зібраного фронтенду."""
    base = root.resolve()
    target = (base / path).resolve()
    return target if path and target.is_relative_to(base) and target.is_file() else None


@app.get("/{path:path}", include_in_schema=False)
def spa(path: str):
    if path.startswith("api/"):
        raise HTTPException(404, "Такого методу API немає")
    file = safe_static(DIST, path)
    if file:
        # у файлів збірки хеш в імені, тож їх можна кешувати назавжди
        cache = "public, max-age=31536000, immutable" if path.startswith("assets/") else "no-cache"
        return FileResponse(file, headers={"Cache-Control": cache})
    if path.startswith("assets/") or not (DIST / "index.html").is_file():
        raise HTTPException(404, "Файл не знайдено")
    # index.html не кешується: інакше стара вкладка просить файли попередньої збірки
    return FileResponse(DIST / "index.html", headers={"Cache-Control": "no-cache"})
